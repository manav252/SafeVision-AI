# Contributing to SafeVision AI

Thank you for improving SafeVision AI. This project is an industrial safety intelligence platform combining CCTV analytics, plant context, risk scoring, and response workflows.

## Development Workflow

1. Fork or clone the repository.
2. Create a feature branch.
3. Install dependencies (Python 3.11):

   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt -r requirements-dev.txt
   ```

4. Keep changes scoped and documented.
5. Run the test suite before opening a pull request:

   ```bash
   JWT_SECRET_KEY=local-test-secret-key-at-least-32-chars pytest
   ```

   CI also builds the React site (`npm ci && npm run build`) and both Docker images.

Looking for something to work on? See [docs/ROADMAP.md](docs/ROADMAP.md).

## Code Standards

- Use clear names and small functions.
- Keep safety logic explainable.
- Avoid committing private footage, credentials, or plant-specific data.
- Keep sample data synthetic or licensed for demo use.

## Security

Do not commit `.env`, production keys, CCTV credentials, or real worker identity data.

