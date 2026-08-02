# Contributing to Ghost

Thank you for your interest in contributing to Ghost! Ghost is a deterministic notification execution runtime that separates perception from decision-making. This document provides guidelines and instructions for contributing to the project.

## Table of Contents

- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [Contribution Areas](#contribution-areas)
- [Code Style and Quality](#code-style-and-quality)
- [Testing](#testing)
- [Documentation](#documentation)
- [Submitting Changes](#submitting-changes)
- [Release Process](#release-process)
- [Community and Support](#community-and-support)

## Getting Started

### Prerequisites

- **Python 3.12+** - Backend development
- **Node.js 18+** (Node 22 recommended) - Frontend development
- **Git** - Version control
- **Ollama** (optional) - For enhanced perception features

### First-Time Setup

1. **Fork and clone the repository:**
   ```bash
   git clone https://github.com/your-username/ghost.git
   cd ghost
   ```

2. **Run the automated setup:**
   ```bash
   # Windows PowerShell
   .\start.ps1
   
   # macOS/Linux
   ./start.sh
   ```

   This will create virtual environments, install dependencies, and start the development servers.

3. **Verify installation:**
   - Backend: Visit `http://127.0.0.1:8000/health`
   - Frontend: Visit `http://127.0.0.1:3000`
   - API Docs: Visit `http://127.0.0.1:8000/docs`

## Development Setup

### Backend Development

```bash
# Create virtual environment (if not using start script)
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
python -m pip install -e ".[dev,media]"

# Run development server
uvicorn backend.app.main:app --reload --port 8000
```

### Frontend Development

```bash
cd frontend

# Install dependencies
npm install
# or
pnpm install

# Run development server
npm run dev
# or
pnpm dev
```

### Running Tests

```bash
# Backend tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=backend --cov=router --cov-report=html

# Frontend tests
cd frontend
npm test
# or
pnpm test
```

## Project Structure

```
ghost/
├── backend/              # FastAPI backend services
│   ├── app/             # Main application entry point
│   ├── media/           # Media understanding engine (OCR, STT)
│   ├── evidence/        # Evidence extraction engine
│   ├── context_intelligence/  # User context and relationships
│   ├── matrix/          # Decision matrix scoring
│   ├── routing/         # Policy engine and thresholds
│   ├── runtime/         # Execution orchestration
│   └── evaluation/      # CSV evaluation service
├── frontend/            # Next.js dashboard
│   └── src/            # React components and pages
├── router/              # WhatsApp router competition package
│   ├── dataset.py       # Competition dataset loader
│   ├── media.py         # Media resolution and caching
│   ├── features.py      # Feature bundle builder
│   ├── retrieval.py     # Historical evidence retrieval
│   ├── safety.py        # Safety and scam scoring
│   ├── classifier.py    # Message type classifier
│   ├── policy.py        # Policy engine and overrides
│   └── pipeline.py      # End-to-end prediction pipeline
├── config/              # Configuration files
│   └── routing.yaml     # Decision weights and thresholds
├── docs/                # Documentation
├── examples/            # Example message payloads
├── tests/               # Test suite
└── scripts/             # Utility scripts
```

## Contribution Areas

### 1. Core Runtime (backend/)

**Focus areas:**
- Media understanding improvements (OCR, STT quality)
- Evidence extraction accuracy
- Context intelligence enhancements
- Decision matrix refinements
- Safety and personalization features

**Key considerations:**
- Maintain determinism - same inputs must produce same outputs
- Preserve offline-first capability
- Ensure SHA-256 hashing consistency
- Keep model interfaces optional and fallback-safe

### 2. Router Package (router/)

**Focus areas:**
- Competition dataset handling
- Feature extraction improvements
- Historical retrieval optimization
- Safety scoring accuracy
- Policy engine overrides
- Message classification precision

**Key considerations:**
- Maintain exact output.csv format compliance
- Preserve reproducibility across runs
- Ensure caching consistency
- Keep submission bundle generation working

### 3. Frontend Dashboard (frontend/)

**Focus areas:**
- Mission Control UI improvements
- Replay Engine visualization
- Evaluation dashboard enhancements
- Performance monitoring displays
- User experience improvements

**Key considerations:**
- Maintain TypeScript strict mode
- Preserve responsive design
- Ensure API compatibility
- Keep accessibility standards

### 4. Documentation (docs/)

**Focus areas:**
- Architecture clarity
- API documentation completeness
- Tutorial improvements
- FAQ expansion
- Code examples

**Key considerations:**
- Keep technical accuracy
- Maintain consistency with code
- Update with feature changes
- Include practical examples

## Code Style and Quality

### Python Backend

Ghost uses strict type checking and modern Python practices:

- **Type Hints:** All functions must have type annotations
- **Strict Mode:** Mypy runs with `strict=true`
- **Linting:** Ruff with configured rules
- **Formatting:** Black with 120 character line length
- **Documentation:** Docstrings for public APIs

```bash
# Format code
black backend/ router/

# Lint code
ruff check backend/ router/

# Type check
mypy backend/ router/
```

### TypeScript Frontend

- **Strict Mode:** TypeScript strict mode enabled
- **Linting:** ESLint with configured rules
- **Formatting:** Prettier (if configured)
- **Component Structure:** Follow existing patterns

```bash
cd frontend

# Lint
npm run lint
# or
pnpm lint

# Type check
npm run type-check
# or
pnpm type-check
```

### Quality Checklist

Before submitting changes, ensure:

- [ ] All tests pass (`pytest tests/`)
- [ ] Type checking passes (`mypy backend/ router/`)
- [ ] Linting passes (`ruff check backend/ router/`)
- [ ] Formatting applied (`black backend/ router/`)
- [ ] Frontend builds successfully (`npm run build`)
- [ ] Frontend tests pass (`npm test`)
- [ ] Documentation updated if needed
- [ ] No new security vulnerabilities

## Testing

### Backend Testing

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_safety.py -v

# Run with coverage
pytest tests/ --cov=backend --cov=router --cov-report=html

# Run specific test
pytest tests/test_safety.py::test_scam_detection -v
```

### Frontend Testing

```bash
cd frontend

# Run all tests
npm test

# Run in watch mode
npm test -- --watch

# Run with coverage
npm test -- --coverage
```

### Integration Testing

For end-to-end testing:

```bash
# Start services
python -m pip install -e ".[dev]"
uvicorn backend.app.main:app --reload --port 8000 &
cd frontend && npm run dev &

# Run integration tests
pytest tests/integration/ -v
```

### Writing Tests

**Backend test example:**

```python
import pytest
from ghost.safety import SafetyEngine

def test_scam_detection():
    engine = SafetyEngine()
    result = engine.analyze("URGENT: Click this link now!")
    assert result.is_scam == True
    assert result.confidence > 0.8
```

**Frontend test example:**

```typescript
import { render, screen } from '@testing-library/react';
import DecisionCard from '@/components/DecisionCard';

describe('DecisionCard', () => {
  it('renders notify decision correctly', () => {
    render(<DecisionCard action="notify" confidence={0.95} />);
    expect(screen.getByText('notify')).toBeInTheDocument();
  });
});
```

## Documentation

### Code Documentation

- **Python:** Use Google-style docstrings
- **TypeScript:** Use JSDoc comments for public APIs

### Documentation Files

When adding features:

1. Update relevant docs in `docs/`
2. Add examples to `examples/` if applicable
3. Update `README.md` for user-facing changes
4. Update `CHANGELOG.md` (if it exists)

### API Documentation

Backend API documentation is auto-generated from FastAPI via Swagger UI at `/docs`. Ensure:

- Endpoint descriptions are clear
- Request/response schemas are documented
- Example values are provided
- Error responses are documented

## Submitting Changes

### Branch Strategy

1. **Create a feature branch:**
   ```bash
   git checkout -b feature/your-feature-name
   # or
   git checkout -b fix/your-bug-fix
   ```

2. **Make your changes:**
   - Follow code style guidelines
   - Add tests for new functionality
   - Update documentation
   - Run quality checks

3. **Commit your changes:**
   ```bash
   git add .
   git commit -m "feat: add new safety detection rule"
   ```

   **Commit message format:**
   - `feat:` - New feature
   - `fix:` - Bug fix
   - `docs:` - Documentation changes
   - `style:` - Code style changes (formatting)
   - `refactor:` - Code refactoring
   - `test:` - Test additions/changes
   - `chore:` - Maintenance tasks

4. **Push and create PR:**
   ```bash
   git push origin feature/your-feature-name
   ```

   Then create a Pull Request on GitHub.

### Pull Request Guidelines

**PR Description Template:**

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Testing
- [ ] Unit tests added/updated
- [ ] Integration tests pass
- [ ] Manual testing completed

## Checklist
- [ ] Code follows style guidelines
- [ ] Tests pass locally
- [ ] Documentation updated
- [ ] No new warnings/errors
```

### Review Process

1. **Automated checks:** CI/CD will run tests, linting, and type checking
2. **Code review:** Maintainers will review your changes
3. **Feedback:** Address review comments promptly
4. **Approval:** Once approved, your PR will be merged

## Release Process

Releases are managed by maintainers. For version bumps:

1. Update version in `pyproject.toml`
2. Update version in `frontend/package.json`
3. Update `CHANGELOG.md`
4. Create git tag
5. Push to GitHub

## Community and Support

### Getting Help

- **Documentation:** Check `docs/` directory
- **Issues:** Search existing GitHub issues
- **Discussions:** Use GitHub Discussions for questions
- **Email:** ajayagrawalofficial@gmail.com for direct support

### Reporting Issues

When reporting bugs:

1. Search existing issues first
2. Use the issue template
3. Provide:
   - Clear description
   - Steps to reproduce
   - Expected vs actual behavior
   - Environment details
   - Logs/error messages

### Feature Requests

For new features:

1. Check if already requested
2. Provide use case and motivation
3. Suggest implementation approach
4. Consider if it fits Ghost's philosophy

## Design Principles

When contributing to Ghost, keep these principles in mind:

### 1. Determinism First
- Same inputs must always produce same outputs
- Avoid randomness in decision logic
- Cache results consistently
- Hash-based verification

### 2. Local-First Philosophy
- Prefer local over cloud services
- Make external dependencies optional
- Ensure offline operation
- Protect user privacy

### 3. Separation of Concerns
- Perception (evidence extraction) vs Decision (policy application)
- Models describe, code decides
- Clear module boundaries
- Testable components

### 4. Transparency
- Explainable decisions
- Auditable execution
- Clear documentation
- Honest limitations

### 5. Safety
- Default to secure behavior
- Validate all inputs
- Handle failures gracefully
- Never expose user data

## Recognition

Contributors will be recognized in:
- CONTRIBUTORS.md file
- Release notes
- Project documentation

Thank you for contributing to Ghost and helping make notification routing more transparent, deterministic, and user-respecting!

---

For questions about contributing, contact: ajayagrawalofficial@gmail.com