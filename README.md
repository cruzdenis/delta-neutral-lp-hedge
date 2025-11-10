# Delta-Neutral LP Hedge Application

This application provides a complete solution for operating and visualizing a delta-neutral liquidity provider (LP) strategy. It combines an LP position on Aerodrome (Base L2) with perpetual short hedges on Hyperliquid.

## Features

- **Delta-Neutral Strategy**: ETH/BTC LP on Aerodrome hedged with 50% BTC and 50% ETH shorts on Hyperliquid.
- **Automated Rebalancing**: Automatically recenters the LP range when the price deviates by a configurable threshold (default: 1%).
- **Unit Accounting**: Tracks performance using a quota system (NAV per share), ensuring cash flows don't distort returns. The initial quota price is 1.00.
- **Execution Modes**: Supports both **Manual** execution (with a dry-run confirmation step) and fully **Auto** execution.
- **Safety First**: Includes a comprehensive suite of safety checks (slippage, gas, liquidity, API health, cooldown) to prevent costly errors.
- **Authentication**: Secure login with hashed passwords and role-based access (admin/viewer).
- **Dashboard**: A clean Streamlit interface with KPI cards, performance charts, position overviews, and execution logs.
- **Modular Architecture**: The code is organized into clear, decoupled modules for easy maintenance and extension.
- **Alerting**: Sends notifications for key events via Telegram, Discord, or email.

## Architecture

The application is structured into the following components:

```
app/
  ├─ app.py                      # Main Streamlit UI
  ├─ core/                       # Core business logic
  │   ├─ auth.py                 # Authentication and session management
  │   ├─ config.py               # Environment variable loading
  │   ├─ nav.py                  # Unit accounting (NAV per share)
  │   ├─ pnl.py                  # PnL tracking and attribution
  │   ├─ triggers.py             # Price watcher and cron scheduler
  │   ├─ executor.py             # Execution orchestration (manual/auto)
  │   └─ safety.py               # Pre-execution safety checks
  ├─ integrations/               # Third-party service integrations
  │   ├─ aerodrome.py            # Aerodrome LP/swap functions
  │   └─ hyperliquid.py          # Hyperliquid perpetuals trading
  ├─ strategies/                 # High-level trading strategies
  │   └─ recenter.py             # Core rebalancing logic
  ├─ data/                       # Data storage (CSVs)
  └─ utils/                      # Shared utilities
      ├─ ticks.py                # Price/tick conversions
      ├─ logs.py                 # Structured logging
      └─ alerts.py               # Notification manager
```

## Getting Started

### Prerequisites

- [Docker](https://www.docker.com/get-started)
- [Docker Compose](https://docs.docker.com/compose/install/)

### 1. Clone the Repository

```bash
git clone <repository-url>
cd delta-neutral-lp-hedge
```

### 2. Configure Environment Variables

Create a `.env` file by copying the example file:

```bash
cp .env.example .env
```

Now, edit the `.env` file and fill in your credentials and parameters:

- `STREAMLIT_SECRET_KEY`: A random secret key for the Streamlit session.
- `AUTH_USERS_JSON`: A JSON object of usernames and their bcrypt-hashed passwords. You can generate a hash using the `core/auth.py` script.
- `BASE_RPC_URL`: Your RPC endpoint for the Base L2 network.
- `WALLET_PRIVATE_KEY`: The private key of the wallet that will manage the LP position.
- `AERODROME_ROUTER`: The address of the Aerodrome router contract.
- `HYPERLIQUID_API_KEY` & `HYPERLIQUID_API_SECRET`: Your API credentials for Hyperliquid.
- Notification settings (optional).

**Note**: The current version uses mock data for both Aerodrome and Hyperliquid integrations. To connect to the real services, you will need to complete the Web3.py and REST/WebSocket implementations in the `integrations/` modules.

### 3. Run the Application

Use Docker Compose to build and run the application in a container:

```bash
docker-compose up --build
```

The application will be available at [http://localhost:8501](http://localhost:8501).

### 4. Login

The default credentials are:
- **Username**: `admin`
- **Password**: `admin`

## Usage

- **Dashboard**: The main page provides a high-level overview of your strategy's performance, including NAV, quota price, PnL attribution, and current positions.
- **Controls**: Use the controls section to switch between **Manual** and **Auto** execution modes.
- **Actions**:
  - **Recenter LP**: Initiates the rebalancing process. In Manual mode, it will first show a confirmation dialog with a dry-run summary.
  - **Equalize Shorts Only**: Adjusts the short positions to match the current LP exposure without touching the LP itself.
  - **Dry Run**: Simulates a full recenter operation and displays the expected plan and outcomes without executing any transactions.

## Security

- **Authentication**: All sensitive actions are protected and require admin privileges.
- **Environment Variables**: All secrets and credentials are managed via a `.env` file, which should never be committed to version control.
- **Safety Checks**: The system performs a series of mandatory checks before executing any transaction to protect against slippage, high gas fees, and other risks.
- **Failsafe**: If any step in the rebalancing process fails, the operation is aborted, and the existing short positions are maintained to keep the position hedged.
