.PHONY: setup docker-up docker-down docker-logs docker-ps serve dashboard test clean clean-all

# --- Setup ---
setup:
	cp -n .env.example .env || true
	pip install -r requirements.txt
	PYTHONPATH=src python -c "from db.database import init_db; init_db()"
	@echo "Setup complete. Edit .env with your OPENAI_API_KEY and optionally GEMINI_API_KEY."

# --- Docker ---
docker-up:
	docker compose up -d --build

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

docker-ps:
	docker compose ps

# --- Local Development ---
serve:
	PYTHONPATH=src uvicorn api.app:app --host 0.0.0.0 --port 8000 --reload

dashboard:
	streamlit run src/dashboard/app.py

# --- Testing ---
test:
	PYTHONPATH=src pytest tests/ -v

# --- Cleanup (preserves database) ---
clean:
	docker compose down
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@echo "Cleaned up (database preserved)."

# --- Full cleanup (deletes everything including database) ---
clean-all:
	docker compose down -v
	rm -f data/interviews.db
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@echo "Full cleanup done (database deleted)."
