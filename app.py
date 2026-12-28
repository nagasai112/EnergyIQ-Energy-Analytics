"""Open with python -m streamlit run app.py."""
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="EnergyIQ | Household energy", layout="wide")
st.title("EnergyIQ")
st.caption("SCEAUX, FRANCE   /   ONE HOUSEHOLD   /   HOURLY ENERGY IN kWh")
data = pd.read_csv("results/hourly.csv", parse_dates=["ts"])
meters = ["kitchen", "laundry", "water_ac"]
teal, orange = "#08796c", "#cf521f"

with st.sidebar:
    st.header("Explore the readings")
    dates = st.date_input("Period", (data.ts.min().date(), data.ts.max().date()),
                          min_value=data.ts.min().date(), max_value=data.ts.max().date())
    split = st.radio("Model sample", ["All", "Train", "Test"])
    st.caption("Only complete hours with 24 hours of prior history are included. Gaps are not zero usage.")
if len(dates) != 2:
    st.stop()
view = data[data.ts.between(pd.Timestamp(dates[0]), pd.Timestamp(dates[1]) +
                           pd.Timedelta(days=1), inclusive="left")]
if split != "All":
    view = view[view.split == split.lower()]
if view.empty:
    st.info("No eligible hours in this selection. Expand the period or select All.")
    st.stop()

alerts = view[view.flag == 1].sort_values("score", ascending=False)
by_hour = view.groupby("hour").kwh.mean()
a, b, c, d = st.columns(4)
a.metric("Included hours", f"{len(view):,}")
b.metric("Observed kWh", f"{view.kwh.sum():,.1f}")
c.metric("Peak average hour", f"{by_hour.idxmax():02d}:00")
d.metric("Hours for review", f"{len(alerts):,}")

overview, anomalies, patterns, insights = st.tabs(
    ["Overview", "Anomalies", "Usage profiles", "Energy insights"])
with overview:
    daily = view.set_index("ts").kwh.resample("D").mean()
    fig = px.line(daily, y="kwh", title="Mean energy per observed hour, by day",
                  labels={"ts":"Date", "kwh":"kWh"}, color_discrete_sequence=[teal])
    fig.update_layout(hovermode="x unified")
    st.plotly_chart(fig)
    st.plotly_chart(px.bar(x=by_hour.index, y=by_hour.values,
        labels={"x":"Hour of day", "y":"Mean kWh"}, title="Typical day",
        color_discrete_sequence=[teal]))
with anomalies:
    st.write("Positive scores indicate hours for review. A flag alone cannot establish a fault.")
    fig = px.scatter(view, x="ts", y="kwh", color=view.flag.map({0:"Other", 1:"Review"}),
                     color_discrete_map={"Other":"#adc9ca", "Review":orange},
                     hover_data=["score","mean24","change"], labels={"ts":"Hour","color":"Status"})
    fig.update_traces(marker_size=5)
    st.plotly_chart(fig)
    st.dataframe(alerts[["ts","kwh","mean24","change","score","profile"]], hide_index=True)
    st.download_button("Export selected flags", alerts.to_csv(index=False), "flags.csv")
    with st.expander("How reliable is detection?"):
        st.write("Fixed experiment across the entire test set. Only injected spikes count as positives.")
        st.dataframe(pd.read_csv("results/benchmark.csv").round(3), hide_index=True)
with patterns:
    profiles = view.groupby("profile")[["kwh"] + meters].mean()
    st.write("Average energy per hour in each profile. Profile numbers follow training energy levels.")
    st.plotly_chart(px.bar(profiles, x=profiles.index.astype(str), y=meters, barmode="group",
        labels={"value":"Mean kWh","x":"Profile","variable":"Meter"},
        color_discrete_sequence=[teal, orange, "#4764ae"]))
    profiles["hours"] = view.groupby("profile").size()
    st.dataframe(profiles.round(3))
    st.caption("water_ac combines water heating and air conditioning. The meters cover only part of total usage.")
with insights:
    peak = by_hour.idxmax()
    st.subheader(f"Review the {peak:02d}:00 hour first")
    st.write(f"Average use was {by_hour.max():.2f} kWh across {(view.hour == peak).sum()} observed days.")
    loads = view.loc[view.hour == peak, meters].mean().sort_values(ascending=False)
    st.write(f"The largest tracked load at this hour was **{loads.index[0]}** ({loads.iloc[0]:.2f} kWh on average). Check its schedule before considering a change.")
    st.caption("Shifting loads can reduce a peak. Actual cost savings depend on the tariff.")
    heat = view.pivot_table(values="kwh", index=view.ts.dt.dayofweek, columns="hour")
    heat.index = [["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][i] for i in heat.index]
    st.plotly_chart(px.imshow(heat, aspect="auto", color_continuous_scale="Teal",
        labels={"x":"Hour", "y":"Day", "color":"Mean kWh"}, title="Weekly usage"))
