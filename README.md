# MLOps Engineering Technical Assessment

## Setup Instructions

Install dependencies:

pip install -r requirements.txt

## Local Execution

python run.py --input data.csv --config config.yaml \
              --output metrics.json --log-file run.log

## Docker Execution

Build image:

docker build -t mlops-task .

Run container:

docker run --rm mlops-task

## Expected Output

metrics.json structure:

{
  "version": "v1",
  "rows_processed": 10000,
  "metric": "signal_rate",
  "value": 0.4990,
  "latency_ms": 127,
  "seed": 42,
  "status": "success"
}

## Dependencies

- pandas
- numpy
- pyyaml