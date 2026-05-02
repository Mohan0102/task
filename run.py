import pandas as pd
import numpy as np
import yaml
import argparse
import json
import time
import logging
import sys
import io


def normalize_columns(columns):
    normalized = []
    for col in columns:
        col_text = str(col).strip().lower()
        col_text = col_text.lstrip('\ufeff').replace('\r', '')
        normalized.append(col_text)
    return normalized


def load_input_dataframe(path):
    encodings = [None, 'utf-8-sig', 'utf-16', 'utf-16-le', 'utf-16-be', 'latin-1']
    for encoding in encodings:
        try:
            if encoding is None:
                df = pd.read_csv(path)
            else:
                df = pd.read_csv(path, encoding=encoding)

            df.columns = normalize_columns(df.columns)
            if not df.empty and 'close' in df.columns:
                return df
        except Exception:
            continue

    raw = open(path, 'rb').read()
    if raw.startswith(b'\xef\xbb\xbf'):
        raw = raw[3:]
    while raw.startswith(b'\xef\xbf\xbd'):
        raw = raw[3:]

    for encoding in ['utf-8', 'utf-8-sig', 'utf-16', 'utf-16-le', 'utf-16-be']:
        try:
            text = raw.decode(encoding, errors='ignore')
            df = pd.read_csv(io.StringIO(text))
            df.columns = normalize_columns(df.columns)
            if not df.empty and 'close' in df.columns:
                return df
        except Exception:
            continue

    raise Exception("Unable to parse CSV file")


def main(args):
    start_time = time.time()

    logging.basicConfig(filename=args.log_file, level=logging.INFO)
    logging.info("Job started")

    try:
        # Load config
        with open(args.config, 'r') as f:
            config = yaml.safe_load(f)

        seed = config['seed']
        window = config['window']
        version = config['version']

        np.random.seed(seed)

        logging.info(f"Config loaded: {config}")

        # Load data
        df = load_input_dataframe(args.input)
        df.columns = df.columns.astype(str).str.strip().str.lower()

        if df.empty:
            raise Exception("Empty dataset")

        if 'close' not in df.columns:
            raise Exception(f"Missing 'close' column; found columns: {df.columns.tolist()}")

        logging.info(f"Rows loaded: {len(df)}")

        # Rolling mean
        df['rolling_mean'] = df['close'].rolling(window).mean()

        # Signal
        df['signal'] = (df['close'] > df['rolling_mean']).astype(int)

        # Metrics
        rows_processed = len(df)
        signal_rate = df['signal'].mean()
        latency_ms = int((time.time() - start_time) * 1000)

        result = {
            "version": version,
            "rows_processed": rows_processed,
            "metric": "signal_rate",
            "value": round(signal_rate, 4),
            "latency_ms": latency_ms,
            "seed": seed,
            "status": "success"
        }

        logging.info(f"Metrics: {result}")

    except Exception as e:
        result = {
            "version": "v1",
            "status": "error",
            "error_message": str(e)
        }

        logging.error(str(e))

    # Save output
    with open(args.output, 'w') as f:
        json.dump(result, f, indent=4)

    print(json.dumps(result, indent=4))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    parser.add_argument('--config', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--log-file', required=True)

    args = parser.parse_args()
    main(args)