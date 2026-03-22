# QC Indicator Paradox Scanner

Upgrading hospital QC (Quality Control) indicator validation from single-indicator compliance checking to multi-indicator logical consistency checking.

## Project Overview

Automatically detects logical paradoxes between QC indicators (e.g., "antibiotic usage rate" and "hospital infection rate" both "meeting standards" is logically almost impossible), generates paradox reports, and helps hospitals proactively discover and rectify issues before spot inspections.

**Core Innovation**: Upgrading from "single-indicator compliance checking" to "multi-indicator logical consistency checking"

## Features

- **Paradox Detection Engine**: Detects logical contradictions between indicators based on predefined rules + LLM inference
- **Indicator Relationship Knowledge Base**: Extensible indicator relationship definitions (positive correlation, negative correlation, impossible simultaneous, etc.)
- **LLM-Assisted Analysis**: Automatically infers hidden relationships between indicators and generates human-readable paradox explanations
- **Multi-Format Reports**: Supports Markdown and HTML output with visualization charts
- **CLI + API Dual Mode**: Command-line tool and REST API service
- **Automatic Learning**: Automatically discovers new indicator relationships based on historical data

## Installation

```bash
# Clone the project
git clone <repo-url>
cd qc-indicator-paradox-scanner

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Configure API Key
cp .env.example .env
# Edit .env to add your OpenAI API Key
```

## Quick Start

### Command Line Mode

```bash
# Basic usage
python -m src.main --input data/sample_indicators.csv --output reports/

# Use LLM analysis
python -m src.main --input data/sample_indicators.csv --use-llm --api-key YOUR_KEY

# Generate HTML report
python -m src.main --input data/sample_indicators.csv --format html --output reports/

# Batch processing
python -m src.main --batch --input-dir data/ --output reports/

# Incremental analysis
python -m src.main --input data/new_data.csv --incremental --output reports/
```

### Shell Auto-Completion

The project supports bash and zsh command completion for quick input of subcommands and options.

#### Install Bash Completion

```bash
# Generate completion script
python -m src.main --install-completion bash

# Install to system (requires sudo)
sudo cp scripts/bash_completion.sh /bash_completion.d/

# Or manually add to ~/.bashrc
echo 'source /path/to/scripts/bash_completion.sh' >> ~/.bashrc
source ~/.bashrc
```

#### Install Zsh Completion

```bash
# Generate completion script
python -m src.main --install-completion zsh

# Install to ~/.zsh/completions/
mkdir -p ~/.zsh/completions
cp scripts/_qc_paradox_scanner ~/.zsh/completions/

# Add to ~/.zshrc (if not already there)
echo 'fpath=(~/.zsh/completions $fpath)' >> ~/.zshrc
echo 'autoload -Uz compinit' >> ~/.zshrc
source ~/.zshrc
```

#### Using Completion

After installation, press **Tab** when typing `qc-paradox-scanner` or `python -m src.main` to get completion suggestions:

```bash
# Enter subcommand
qc-paradox-scanner <TAB><TAB>
analyze  batch    compare  kb       serve

# Enter options
qc-paradox-scanner analyze --<TAB><TAB>
--api-key  --config  --format  --help    --input   --kb ...
```

### API Service Mode

```bash
# Start API service (using serve subcommand)
python -m src.main serve

# Specify host and port
python -m src.main serve --host 127.0.0.1 --port 8000

# Enable hot reload (development mode)
python -m src.main serve --reload

# Install API dependencies (if not already installed)
pip install -r api_requirements.txt
```

**API Documentation**: After the service starts, visit `http://localhost:8000/docs` to view the interactive API documentation (Swagger UI).

#### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/analyze` | POST | Analyze paradoxes in data file |
| `/knowledge-base/update` | POST | Dynamically update knowledge base |
| `/paradoxes/{id}` | GET | Get specific paradox details |
| `/reload-knowledge-base` | POST | Reload knowledge base |

#### API Usage Examples

```bash
# Health check
curl http://localhost:8000/health

# Analyze data file
curl -X POST http://localhost:8000/analyze \
  -F "file=@data/sample_indicators.csv" \
  -F "hospital_name=Test Hospital" \
  -F "analysis_period=2024 Q1" \
  -F "use_llm=false"

# Dynamically add knowledge base rules
curl -X POST http://localhost:8000/knowledge-base/update \
  -H "Content-Type: application/json" \
  -d '{
    "source_indicator": "Average Length of Stay",
    "target_indicator": "Bed Occupancy Rate",
    "relation_type": "suspicious",
    "description": "Long average stay with high bed occupancy may indicate hospital management issues",
    "confidence": 0.85
  }'

# Reload knowledge base
curl -X POST http://localhost:8000/reload-knowledge-base
```

## Data Format

Input CSV file format:

| indicator_name | period | value | unit | department |
|----------------|--------|-------|------|------------|
| Antibiotic Usage Rate | 2024-01 | 52.3 | % | Hospital-wide |
| Hospital Infection Rate | 2024-01 | 1.2 | % | Hospital-wide |
| ... | ... | ... | ... | ... |

## Sample Data

The project provides two sample datasets for quick experience and performance testing:

### Small-Scale Dataset (data/sample_indicators.csv)

- **Scale**: 8 indicators × 12 months (2024-01 to 2024-12)
- **Departments**: Hospital-wide (1 dimension)
- **Records**: 96 entries
- **Contains paradoxes**:
  - **Antibiotic Usage Rate + Hospital Infection Rate**: During 2024-05 to 2024-07, antibiotic usage rate dropped sharply to 0.3-0.5% (suspected data anomaly), while hospital infection rate simultaneously decreased abnormally, triggering "impossible simultaneous" paradox
  - **Average Length of Stay + Readmission Rate**: During 2024-10 to 2024-12, average length of stay continuously increased (7.3→8.9 days), but readmission rate simultaneously decreased (8.3%→2.8%), triggering "trend contradiction" paradox
  - **Medical Record Revision Rate + Prescription Qualification Rate**: During 2024-05 to 2024-07, both "abnormally met standards" (medical record revision rate 2.8-3.2%, prescription qualification rate 98.5-99.5%), triggering "suspicious simultaneous compliance" paradox

```bash
# Run demo with small dataset
python -m src.main -i data/sample_indicators.csv -o output_demo/ -f both
```

### Large-Scale Dataset (data/sample_indicators_large.csv)

- **Scale**: 9 indicators × 24 months (2023-01 to 2024-12)
- **Departments**: 50 departments (Department 1 to Department 50)
- **Records**: 10,800 entries
- **Contains paradoxes**: Departments 5, 12, 23, and 38 show combined paradoxes of abnormally low antibiotic usage rate with abnormally high hospital infection rate in the second half of 2024
- **Purpose**: Performance testing, batch department comparison analysis

```bash
# Run performance testing with large dataset
python -m src.main -i data/sample_indicators_large.csv -o output_large/ -f both --verbose
```

## Configuration

### Configuration File

The project uses YAML format configuration file, default is `config/default_config.yaml`.

```bash
# Use custom configuration file
python -m src.main -i data/sample_indicators.csv --config /path/to/config.yaml
```

### Configuration Options

#### Knowledge Base Configuration (knowledge_base)

| Config Item | Description | Default Value |
|-------------|-------------|---------------|
| path | Knowledge base file path | config/knowledge_base.json |
| auto_validate | Automatically validate knowledge base integrity | true |
| unknown_indicator_strategy | Unknown indicator handling strategy | warn |

#### LLM Configuration (llm)

| Config Item | Description | Default Value |
|-------------|-------------|---------------|
| provider | LLM provider | openai |
| openai.model | OpenAI model | gpt-4o |
| anthropic.model | Anthropic model | claude-3-5-sonnet |

```yaml
llm:
  provider: "openai"  # openai / anthropic / local
  openai:
    model: "gpt-4o"
    temperature: 0.7
```

#### Paradox Detection Configuration (detection)

| Config Item | Description | Default Value |
|-------------|-------------|---------------|
| impossible.enabled | Enable impossible combination detection | true |
| suspicious.enabled | Enable suspicious combination detection | true |
| trend.enabled | Enable trend contradiction detection | true |
| trend.window_size | Sliding window size | 3 |

#### Report Configuration (report)

| Config Item | Description | Default Value |
|-------------|-------------|---------------|
| theme | Report theme | default |
| default_format | Default output format | markdown |

#### API Service Configuration (api)

| Config Item | Description | Default Value |
|-------------|-------------|---------------|
| host | Service listen address | 0.0.0.0 |
| port | Service listen port | 8000 |

#### Notification Configuration (notifications)

Supports Slack, DingTalk, and Email notification channels. Need to enable and configure in `config/default_config.yaml`.

```yaml
notifications:
  enabled: true
  channels:
    slack:
      enabled: true
      webhook_url: "https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
    dingtalk:
      enabled: true
      webhook_url: "https://oapi.dingtalk.com/robot/send?access_token=YOUR_TOKEN"
    email:
      enabled: true
      smtp_host: "smtp.example.com"
      smtp_port: 587
      smtp_user: "user@example.com"
      smtp_password: "password"
      from_addr: "scanner@example.com"
      to_addrs:
        - "admin@example.com"
        - "manager@example.com"
```

**Using Notification Feature:**

```bash
# Send notification after analysis
python -m src.main -i data/sample_indicators.csv --notify -o reports/
```

#### Logging Configuration (logging)

| Config Item | Description | Default Value |
|-------------|-------------|---------------|
| level | Log level | INFO |
| output | Log output method | console |

#### Performance Configuration (performance)

| Config Item | Description | Default Value |
|-------------|-------------|---------------|
| workers | Number of parallel processing workers (0=auto) | 0 |
| profiling | Enable performance profiling | false |

### Environment Variables

| Variable Name | Description |
|---------------|-------------|
| QC_SCANNER_CONFIG | Default configuration file path |
| OPENAI_API_KEY | OpenAI API key |
| ANTHROPIC_API_KEY | Anthropic API key |
| SLACK_WEBHOOK_URL | Slack Incoming Webhook URL |
| DINGTALK_WEBHOOK_URL | DingTalk group robot Webhook URL |
| SMTP_HOST | Email SMTP server address |
| SMTP_PORT | Email SMTP port |
| SMTP_USER | Email SMTP username |
| SMTP_PASSWORD | Email SMTP password |
| EMAIL_FROM | Email sender address |
| EMAIL_TO | Email recipient address (comma-separated) |

## Incremental Analysis

Supports incremental analysis mode, only analyzing newly added month data to avoid redundant full analysis.

### Basic Usage

```bash
# First run: full analysis
python -m src.main -i data/sample_indicators.csv -o reports/

# Subsequent runs: enable incremental mode
# Only analyze newly added month data, cached results for repeated data
python -m src.main -i data/new_data.csv --incremental -o reports/
```

### How Incremental Analysis Works

1. On first analysis, the system calculates data hash and caches analysis results
2. On subsequent runs, look up cache based on data hash value
3. If cache is found, only analyze newly added months
4. If cache is not found, perform full analysis and update cache

### Clear Cache

```bash
# Clear all cached analysis results
python -m src.main --clear-cache

# After clearing, running again will perform full analysis
python -m src.main -i data/sample_indicators.csv --incremental -o reports/
```

### Cache File Location

Cache files are stored in `data/.cache/` directory, with filename format `analysis_<hash>.json`.

## Knowledge Base Management

The project provides complete knowledge base import/export and management functions, supporting interactive editing.

### Validate Knowledge Base

Check knowledge base completeness and validity:

```bash
# Validate default knowledge base
python -m src.main kb validate

# Validate specified knowledge base
python -m src.main kb validate --kb config/knowledge_base.json
```

Validation includes:
- Check if required fields are complete
- Check if relationship types are valid
- Check if confidence values are in valid range
- Detect circular references and unreasonable relationships
- Count relationships by type

### Export Knowledge Base

Supports exporting in JSON, CSV, and Excel formats:

```bash
# Export as JSON (default)
python -m src.main kb export --kb config/knowledge_base.json -o exported_kb.json

# Export as CSV
python -m src.main kb export --kb config/knowledge_base.json -o exported_kb.csv --format csv

# Export as Excel
python -m src.main kb export --kb config/knowledge_base.json -o exported_kb.xlsx --format excel
```

Exported CSV/Excel files contain the following fields:
- source_indicator: Source indicator name
- target_indicator: Target indicator name
- relation_type: Relationship type
- description: Relationship description
- confidence: Confidence level

### Import Knowledge Base

Supports importing knowledge base from external files, with option to merge into existing knowledge base:

```bash
# Import to new file
python -m src.main kb import --input external_kb.csv -o new_kb.json

# Merge into existing knowledge base (skips existing relationships by default)
python -m src.main kb import --input external_kb.csv --kb config/knowledge_base.json -o merged_kb.json

# Overwrite existing relationships during merge
python -m src.main kb import --input external_kb.csv --kb config/knowledge_base.json --overwrite -o merged_kb.json
```

Import function automatically:
- Validates data integrity
- Standardizes relationship types (invalid types default to suspicious)
- Adjusts confidence to valid range (0-1)
- Skips invalid records missing required fields

### Interactive Editing

Start interactive editor to add, edit, and delete knowledge base rules:

```bash
# Edit default knowledge base
python -m src.main kb edit

# Edit specified knowledge base and save to new file
python -m src.main kb edit --kb config/knowledge_base.json -o edited_kb.json
```

Interactive editor supports:
- 1. List all relationships
- 2. Add new relationship
- 3. Edit existing relationship
- 4. Delete relationship
- 5. Validate knowledge base
- 0. Exit editor

Will ask whether to save changes after editing.

## Knowledge Base Auto-Learning

Based on historical data, automatically discover new relationships between indicators using statistical methods (Pearson/Spearman correlation coefficient).

### Usage

#### Method 1: Use kb suggest subcommand

```bash
# Basic usage
python -m src.main kb suggest -i data/sample_indicators.csv

# Specify output file
python -m src.main kb suggest -i data/sample_indicators.csv -o my_suggestions.json

# Specify correlation threshold and confidence
python -m src.main kb suggest -i data/sample_indicators.csv --threshold 0.6 --min-confidence 0.7

# Exclude existing relationships in knowledge base
python -m src.main kb suggest -i data/sample_indicators.csv --kb config/knowledge_base.json

# Use Spearman correlation coefficient (more robust to non-linear relationships)
python -m src.main kb suggest -i data/sample_indicators.csv --method spearman
```

#### Method 2: Auto-run after analysis

```bash
# Auto-run learner after analysis
python -m src.main -i data/sample_indicators.csv --auto-learn -o reports/

# Only run learner after analysis (don't generate paradox report)
python -m src.main -i data/sample_indicators.csv --suggest-kb -o reports/
```

### Auto-Learning Parameters

| Parameter | Description | Default Value |
|-----------|-------------|---------------|
| `--threshold` | Correlation coefficient threshold (absolute value), relationships below this value are filtered | 0.5 |
| `--min-confidence` | Minimum confidence, relationships below this value are filtered | 0.6 |
| `--method` | Correlation calculation method: `pearson` or `spearman` | pearson |

### Confidence Calculation

Confidence is comprehensively calculated based on three factors:

1. **Correlation Strength** (0-0.4): The closer the absolute correlation coefficient is to 1, the higher the confidence
2. **Statistical Significance** (0-0.4): The smaller the p-value, the higher the confidence (full score for p<0.001)
3. **Sample Size** (0-0.2): More data points, higher confidence (full score for ≥30)

### Output Format

Auto-learning results are saved in JSON format with the following fields:

```json
{
  "version": "1.0",
  "suggestions": [
    {
      "source_indicator": "Indicator A",
      "target_indicator": "Indicator B",
      "relation_type": "positive",
      "description": "Data analysis found strong positive correlation between [Indicator A] and [Indicator B], possibly due to common influencing factors",
      "confidence": 0.86,
      "auto_learned": true,
      "correlation": 0.89,
      "p_value": 0.0001,
      "sample_size": 12
    }
  ],
  "metadata": {
    "count": 15,
    "generated_by": "auto_learner"
  }
}
```

### Usage Recommendations

1. **Review Before Adding**: Auto-discovered relationships should be used as suggestions, need domain expert review before adding to knowledge base
2. **Adjust Thresholds**: If too many/few relationships are found, adjust `--threshold` and `--min-confidence`
3. **Sample Size Note**: Statistical results may be unreliable when sample size is too small (<10)
4. **Combine Domain Knowledge**: Some statistical correlations may be coincidental, need to judge based on medical business knowledge

## Project Structure

```
qc-indicator-paradox-scanner/
├── src/
│   ├── __init__.py
│   ├── main.py           # CLI main entry
│   ├── data_reader.py    # Data reading
│   ├── knowledge_base.py # Indicator relationship knowledge base
│   ├── rule_engine.py    # Paradox detection rule engine
│   ├── llm_module.py     # LLM analysis module
│   ├── report_generator.py # Report generation
│   ├── visualization.py  # Visualization charts
│   ├── config.py         # Configuration management
│   ├── analysis_cache.py # Incremental analysis cache
│   ├── auto_learner.py   # Auto learning
│   ├── notifiers.py      # Notification integration
│   ├── api_server.py     # FastAPI REST API service
│   ├── llm_providers.py  # Multi-API provider support
│   ├── kb_manager.py     # Knowledge base import/export management
│   └── shell_completion.py # Shell command completion generator
├── config/
│   ├── default_config.yaml
│   └── knowledge_base.json
├── data/
│   ├── sample_indicators.csv          # 12-month sample data (96 entries)
│   └── sample_indicators_large.csv    # Large-scale test data (50 departments × 24 months, 10800 entries)
├── templates/
│   └── report_template.html
├── tests/
│   └── ...
├── scripts/
│   ├── install_bash_completion.sh
│   └── install_zsh_completion.sh
├── requirements.txt
├── api_requirements.txt  # API service additional dependencies
└── README.md
```

## Docker Usage

The project provides Docker support for running without installing Python environment.

### Quick Start

```bash
# Build Docker image
docker build -t qc-paradox-scanner .

# View help
docker run --rm -v $(pwd)/data:/app/data qc-paradox-scanner --help

# Analyze sample data
docker run --rm -v $(pwd)/data:/app/data -v $(pwd)/output:/app/output \
    qc-paradox-scanner -i data/sample_indicators.csv -o /app/output
```

### Using Docker Compose (Recommended)

```bash
# Start API service
docker-compose up qc-scanner

# Run in background
docker-compose up -d qc-scanner

# View logs
docker-compose logs -f qc-scanner

# Stop service
docker-compose down
```

### Docker Command Line Mode

```bash
# CLI basic usage
docker run --rm -v $(pwd)/data:/app/data qc-paradox-scanner \
    -i data/sample_indicators.csv -o /app/output

# Use LLM analysis
docker run --rm -v $(pwd)/data:/app/data -v $(pwd)/.env:/app/.env:ro \
    qc-paradox-scanner -i data/sample_indicators.csv --use-llm

# Batch processing
docker run --rm -v $(pwd)/data:/app/data -v $(pwd)/output:/app/output \
    qc-paradox-scanner --batch --input-dir /app/data -o /app/output

# Knowledge base management
docker run --rm -v $(pwd)/config:/app/config qc-paradox-scanner kb validate
```

### Docker API Service Mode

```bash
# Start API service
docker run --rm -p 8000:8000 \
    -v $(pwd)/data:/app/data \
    -v $(pwd)/config:/app/config \
    -v $(pwd)/.env:/app/.env:ro \
    qc-paradox-scanner serve

# Or use docker-compose
docker-compose up qc-scanner-api
```

### Data Mount Explanation

| Host Path | Container Path | Description |
|-----------|----------------|-------------|
| `./data` | `/app/data` | Sample data and input files (read-only) |
| `./config` | `/app/config` | Configuration files (read-only) |
| `./output` | `/app/output` | Analysis report output (needs write) |
| `./logs` | `/app/logs` | Log files (needs write) |
| `./.env` | `/app/.env` | Environment variables (read-only) |

### Environment Variable Configuration

Create `.env` file on host:

```bash
OPENAI_API_KEY=your_api_key_here
ANTHROPIC_API_KEY=your_anthropic_key_here
```

## Testing

```bash
# Run all tests
pytest tests/

# Run tests and generate coverage report
pytest tests/ --cov=src --cov-report=html

# Run specific test
pytest tests/test_rule_engine.py -v
```

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
