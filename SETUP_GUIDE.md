# Setup Guide - Delta-Neutral LP Hedge

This guide provides step-by-step instructions for setting up and deploying the Delta-Neutral LP Hedge application.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Installation](#installation)
3. [Configuration](#configuration)
4. [Running the Application](#running-the-application)
5. [Connecting to Real APIs](#connecting-to-real-apis)
6. [Security Best Practices](#security-best-practices)
7. [Troubleshooting](#troubleshooting)

## Prerequisites

Before you begin, ensure you have the following installed on your system:

- **Python 3.11+**: The application requires Python 3.11 or higher.
- **pip**: Python package installer.
- **Docker** (optional): For containerized deployment.
- **Docker Compose** (optional): For easier container orchestration.

You will also need:

- A wallet with funds on **Base L2** for LP operations.
- An account on **Hyperliquid** with API credentials.
- (Optional) Telegram bot token, Discord webhook, or email SMTP credentials for notifications.

## Installation

### Option 1: Local Installation

1. **Clone the repository**:

   ```bash
   git clone <repository-url>
   cd delta-neutral-lp-hedge
   ```

2. **Create a virtual environment**:

   ```bash
   python3.11 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

### Option 2: Docker Installation

1. **Clone the repository**:

   ```bash
   git clone <repository-url>
   cd delta-neutral-lp-hedge
   ```

2. **Build the Docker image**:

   ```bash
   docker-compose build
   ```

## Configuration

### 1. Create Environment File

Copy the example environment file and edit it with your credentials:

```bash
cp .env.example .env
```

### 2. Configure Environment Variables

Open the `.env` file in your favorite text editor and configure the following variables:

#### Application Settings

- `APP_ENV`: Set to `development`, `staging`, or `production`.
- `STREAMLIT_SECRET_KEY`: A random secret key for session management. Generate one using:
  
  ```bash
  python -c "import secrets; print(secrets.token_hex(32))"
  ```

#### Authentication

- `AUTH_USERS_JSON`: A JSON object mapping usernames to bcrypt-hashed passwords.

  To generate a password hash, run:

  ```bash
  python -c "from core.auth import generate_password_hash; print(generate_password_hash('your_password'))"
  ```

  Then add it to the JSON:

  ```json
  {"admin":"$2b$12$...", "viewer":"$2b$12$..."}
  ```

#### Aerodrome (Base L2) Configuration

- `BASE_RPC_URL`: Your RPC endpoint for Base L2 (e.g., `https://mainnet.base.org`).
- `WALLET_PRIVATE_KEY`: The private key of your wallet (without the `0x` prefix).
- `AERODROME_SUBGRAPH_URL`: The Aerodrome Subgraph endpoint.
- `AERODROME_ROUTER`: The address of the Aerodrome router contract.
- `AERODROME_POOL_ETH_BTC`: The address of the ETH/BTC pool.

#### Hyperliquid Configuration

- `HYPERLIQUID_API_KEY`: Your Hyperliquid API key.
- `HYPERLIQUID_API_SECRET`: Your Hyperliquid API secret.
- `HYPERLIQUID_BASE_URL`: The Hyperliquid API base URL (default: `https://api.hyperliquid.xyz`).

#### Strategy Parameters

- `WATCH_INTERVAL_MIN`: How often to check prices (in minutes, default: 10).
- `CRON_FULL_CHECK_HOURS`: How often to perform a full system check (in hours, default: 12).
- `RANGE_TOTAL`: Total LP range as a decimal (default: 0.30 for ±15%).
- `RECENTER_TRIGGER`: Deviation threshold to trigger recenter (default: 0.01 for 1%).
- `HYSTERESIS_REENTRY`: Minimum price movement to re-enter after recenter (default: 0.002 for 0.2%).
- `SLIPPAGE_BPS`: Maximum slippage in basis points (default: 20 for 0.2%).
- `GAS_CAP_NATIVE`: Maximum gas cost in native currency (default: 0.01 ETH).
- `COOLDOWN_HOURS`: Minimum hours between executions (default: 2).

#### Notification Settings (Optional)

- `TELEGRAM_BOT_TOKEN`: Your Telegram bot token.
- `TELEGRAM_CHAT_ID`: Your Telegram chat ID.
- `DISCORD_WEBHOOK_URL`: Your Discord webhook URL.
- `EMAIL_SMTP_SERVER`: SMTP server address.
- `EMAIL_SMTP_PORT`: SMTP port (default: 587).
- `EMAIL_FROM`: Sender email address.
- `EMAIL_TO`: Recipient email address.
- `EMAIL_PASSWORD`: Email account password.

### 3. Verify Configuration

You can verify your configuration by running:

```bash
python -c "from core.config import config; print(config.validate())"
```

If all critical parameters are set, it will print `True`.

## Running the Application

### Option 1: Local Execution

Activate your virtual environment and run:

```bash
streamlit run app.py
```

The application will be available at [http://localhost:8501](http://localhost:8501).

### Option 2: Docker Execution

Run the application using Docker Compose:

```bash
docker-compose up
```

The application will be available at [http://localhost:8501](http://localhost:8501).

To run in detached mode:

```bash
docker-compose up -d
```

To stop the application:

```bash
docker-compose down
```

## Connecting to Real APIs

The current implementation uses **mock mode** for both Aerodrome and Hyperliquid integrations. To connect to the real services, you need to complete the following steps:

### Aerodrome Integration

1. Open `integrations/aerodrome.py`.
2. Set `mock_mode=False` when initializing the client.
3. Implement the Web3.py contract calls for:
   - `remove_liquidity()`: Call the router's `decreaseLiquidity()` and `collect()` functions.
   - `swap()`: Call the router's `swapExactTokensForTokens()` function.
   - `mint_position()`: Call the router's `mint()` function with calculated tick ranges.
   - `get_position()`: Query the Subgraph or contract for position details.

### Hyperliquid Integration

1. Open `integrations/hyperliquid.py`.
2. Set `mock_mode=False` when initializing the client.
3. Implement the REST API calls for:
   - `get_mark_price()`: GET `/info/mark_price`.
   - `get_funding_rate()`: GET `/info/funding`.
   - `get_position()`: GET `/info/user_positions`.
   - `adjust_short()`: POST `/exchange/order` with appropriate parameters.

Refer to the official Aerodrome and Hyperliquid API documentation for detailed endpoint specifications.

## Security Best Practices

1. **Never commit the `.env` file**: Ensure `.env` is listed in `.gitignore`.
2. **Use strong passwords**: Generate strong, unique passwords and hash them with bcrypt.
3. **Rotate API keys regularly**: Periodically regenerate your API keys and update the `.env` file.
4. **Limit wallet permissions**: Use a dedicated wallet for this application with only the necessary funds.
5. **Enable 2FA**: Enable two-factor authentication on all exchange accounts.
6. **Monitor logs**: Regularly review the application logs for suspicious activity.
7. **Use HTTPS**: When deploying to production, ensure the application is served over HTTPS.

## Troubleshooting

### Issue: Application won't start

- **Check Python version**: Ensure you're using Python 3.11 or higher.
- **Check dependencies**: Run `pip install -r requirements.txt` again.
- **Check environment variables**: Verify that all required variables are set in `.env`.

### Issue: Authentication fails

- **Check password hash**: Ensure the password hash in `AUTH_USERS_JSON` is correct.
- **Regenerate hash**: Use the `generate_password_hash()` function to create a new hash.

### Issue: API health checks fail

- **Check network connectivity**: Ensure your server can reach the Aerodrome and Hyperliquid APIs.
- **Check API credentials**: Verify that your API keys are correct and have the necessary permissions.
- **Check mock mode**: If you're testing, ensure `mock_mode=True` in the integration clients.

### Issue: Transactions fail

- **Check wallet balance**: Ensure your wallet has sufficient funds for gas and transactions.
- **Check slippage settings**: Increase the `SLIPPAGE_BPS` parameter if transactions are failing due to slippage.
- **Check gas settings**: Increase the `GAS_CAP_NATIVE` parameter if transactions are failing due to high gas costs.

For additional support, please consult the application logs in the `logs/` directory.
