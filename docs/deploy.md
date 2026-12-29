# Hosting the demo

The app runs on Streamlit Community Cloud, with PostgreSQL on Neon and MongoDB on Atlas. All three have a free plan.

1. **Neon** (https://neon.com): create a project in a US region and copy the connection string. Use this database for nothing else, because loading demo data clears it.
2. **MongoDB Atlas** (https://www.mongodb.com/atlas): create a free M0 cluster and a database user. Under Network Access allow `0.0.0.0/0`, because the addresses that Streamlit calls from can change. Use a long generated password, since that is then the only protection. Copy the driver connection string and put the password in it.
3. **Streamlit** (https://share.streamlit.io): sign in with GitHub, choose **Create app**, then this repository, branch `main` and file `ui.py`.
4. Under **Advanced settings** choose Python 3.11 and paste this into **Secrets**, with your own values:

```toml
APP_PASSWORD = "choose-a-password"
GROQ_API_KEY = "..."
LLM_PROVIDER = "groq"
LLM_MODEL = "openai/gpt-oss-120b"
EMBEDDINGS = "e5"
PG_DSN = "postgresql://...neon.tech/neondb?sslmode=require"
MONGO_URL = "mongodb+srv://USER:PASSWORD@...mongodb.net/"
MONGO_DB = "repair"
LANGSMITH_TRACING = "false"
```

5. Deploy, open the app, enter the password and press **Load demo data**.

**Good to know**

- Visits are always for tomorrow, so the app asks to load data again each day. **Start again with fresh data** is at the bottom of the Schedule board.
- Everyone who opens the demo shares one schedule and one Groq quota.
- The first question to the FAQ is slow, because the search model is downloaded then.
