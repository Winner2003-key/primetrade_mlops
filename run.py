import argparse
import json
import logging
import os
import sys
import time
import yaml
import numpy as np
import pandas as pd


def setup_logging(log_file: str):
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )


def load_config(config_path: str):
    if not os.path.exists(config_path):
        raise FileNotFoundError("Configuration file not found.")

    try:
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ValueError("Invalid YAML configuration format.")

    if config is None:
        raise ValueError("Configuration file is empty.")

    if not isinstance(config, dict):
        raise ValueError("Invalid configuration structure.")

    required_fields = ["seed", "window", "version"]
    for field in required_fields:
        if field not in config:
            raise ValueError(f"Missing required config field: {field}")
        
    

    return config


def load_data(input_path: str):
    if not os.path.exists(input_path):
        raise FileNotFoundError("Input CSV file not found.")

    try:
        df = pd.read_csv(input_path)
    except Exception:
        raise ValueError("Invalid CSV file format.")
    
    #  Detect single-column broken CSV
    if len(df.columns) == 1:
        logging.warning("Detected single-column CSV. Attempting to clean quoted CSV format.")

        # Reload using manual split
        df = pd.read_csv(input_path, header=None)

        # Remove surrounding quotes
        df[0] = df[0].str.replace('"', '', regex=False)

        # Split by comma
        df = df[0].str.split(",", expand=True)

        # First row is header
        df.columns = df.iloc[0]
        df = df[1:]

    
    # Check if file is empty after loading
    if df.empty:
        raise ValueError("Input CSV file is empty.")
    
    

    required_columns = [
        "timestamp",
        "open",
        "high",
        "low",
        "close",
        "volume_btc",
        "volume_usd"
    ]

    missing_columns = [col for col in required_columns if col not in df.columns]

    if missing_columns:
        raise ValueError(f"Missing required columns: {', '.join(missing_columns)}")
    
    # Convert numeric columns
    numeric_cols = ["open", "high", "low", "close", "volume_btc", "volume_usd"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    
    # Check if close column is numeric
    if not pd.api.types.is_numeric_dtype(df["close"]):
        raise ValueError("Column 'close' must be numeric.")

    
    # Check missing values in close column
    missing_close = df["close"].isna().sum()

    if missing_close > 0:
        raise ValueError(f"{missing_close} rows have missing 'close' values. Cannot compute signals without 'close' data.")
        
    

    return df


def process_data(df: pd.DataFrame, window: int):
    df["rolling_mean"] = df["close"].rolling(window=window).mean()
    df["signal"] = (df["close"] > df["rolling_mean"]).astype(int)
    return df


def write_success_output(output_path, version, rows_processed, signal_rate, latency_ms, seed):
    result = {
        "version": version,
        "rows_processed": rows_processed,
        "metric": "signal_rate",
        "value": round(signal_rate, 4),
        "latency_ms": latency_ms,
        "seed": seed,
        "status": "success"
    }

    with open(output_path, "w") as f:
        json.dump(result, f, indent=2)

    print(json.dumps(result, indent=2))


def write_error_output(output_path, version, error_message):
    result = {
        "version": version,
        "status": "error",
        "error_message": error_message
    }

    with open(output_path, "w") as f:
        json.dump(result, f, indent=2)

    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--log-file", required=True)
    args = parser.parse_args()

    start_time = time.time()

    try:
        setup_logging(args.log_file)
        logging.info("Job started")

        config = load_config(args.config)
        seed = config["seed"]
        window = config["window"]
        version = config["version"]

        logging.info(f"Config loaded: seed={seed}, window={window}, version={version}")

        np.random.seed(seed)

        df = load_data(args.input)
        logging.info(f"Data loaded: {len(df)} rows")

        df = process_data(df, window)
        logging.info(f"Rolling mean calculated with window={window}")
        logging.info("Signals generated")

        rows_processed = len(df)
        signal_rate = df["signal"].mean()

        latency_ms = int((time.time() - start_time) * 1000)

        logging.info(f"Metrics: signal_rate={signal_rate:.4f}, rows_processed={rows_processed}")
        logging.info(f"Job completed successfully in {latency_ms} ms")

        write_success_output(
            args.output,
            version,
            rows_processed,
            signal_rate,
            latency_ms,
            seed
        )

        sys.exit(0)

    except Exception as e:
        latency_ms = int((time.time() - start_time) * 1000)
        error_message = str(e)

        logging.error(f"Error occurred: {error_message}")
        logging.info(f"Job failed in {latency_ms} ms")

        try:
            version = "unknown"
            if os.path.exists(args.config):
                with open(args.config, "r") as f:
                    config = yaml.safe_load(f)
                    version = config.get("version", "unknown")
        except Exception:
            pass

        write_error_output(args.output, version, error_message)
        sys.exit(1)


if __name__ == "__main__":
    main()