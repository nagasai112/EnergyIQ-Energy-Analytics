from streamlit.testing.v1 import AppTest

app = AppTest.from_file("app.py").run(timeout=60)
assert not app.exception, app.exception
assert len(app.tabs) == 4
app.radio[0].set_value("Test").run(timeout=60)
assert not app.exception, app.exception
print("Dashboard passed")
