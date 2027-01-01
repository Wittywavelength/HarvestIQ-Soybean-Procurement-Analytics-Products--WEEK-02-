# HarvestIQ: Malwa Soya
1. `pip install -r requirements.txt`
2. Put the 12 client CSVs in `data/raw/` (never commit them).
3. Put Agmarknet CSVs (Indore, Dewas soybean), as downloaded, in `data/public/`. Record source and date in `docs/public_sources.md`.
4. `python -m src.run` rebuilds everything.
5. `streamlit run app.py`; tests: `python -m pytest`

Docker: `docker build -t harvestiq .` then `docker run -p 8501:8501 -v $PWD/data:/app/data harvestiq`
