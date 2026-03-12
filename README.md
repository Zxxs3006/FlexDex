# Pokédex Card Scanner - Web Version

A web-based Pokémon card scanner app with Pokédex theming.

## Features

- Search for Pokémon cards by name
- View card details and market prices
- User authentication (register/login)
- Build and manage card collections (binders)
- Collection analytics (most valuable, strongest, rarest)

## Deployment

### Deploy to Render (Recommended)

1. Push this folder to a GitHub repository
2. Go to [render.com](https://render.com) and create a new Web Service
3. Connect your GitHub repo
4. Set the following:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
5. Add environment variables:
   - `SECRET_KEY` - A random secret key
   - `DATABASE_URL` - Will be auto-set if you add a PostgreSQL database
   - `POKEMON_TCG_API_KEY` - (Optional) Get one at https://pokemontcg.io

### Deploy to Railway

1. Push to GitHub
2. Go to [railway.app](https://railway.app)
3. Create new project from GitHub repo
4. Add PostgreSQL database
5. Deploy!

### Deploy to PythonAnywhere

1. Upload files to PythonAnywhere
2. Create a new web app with Flask
3. Set up virtual environment and install requirements
4. Configure WSGI file

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `SECRET_KEY` | Flask secret key | Yes |
| `DATABASE_URL` | PostgreSQL connection string | Yes (production) |
| `POKEMON_TCG_API_KEY` | PokémonTCG.io API key | No |

## Local Development

```bash
pip install -r requirements.txt
python app.py
```

Then open http://localhost:5000

## Tech Stack

- **Backend:** Flask, SQLAlchemy
- **Database:** PostgreSQL (production) / SQLite (development)
- **Frontend:** HTML5, CSS3, JavaScript
- **API:** PokémonTCG.io
