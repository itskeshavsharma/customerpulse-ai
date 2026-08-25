# CustomerPulse AI

> AI-Powered Customer Insights, Business Intelligence & Decision Support
> Platform

CustomerPulse AI is a Streamlit-based business intelligence platform
that transforms uploaded business datasets into actionable customer,
sales, vendor, inventory, and operational insights.

## Key Features

### Authentication & Role-Based Access

-   User registration and login
-   Role-based access
-   Admin and Vendor portals
-   Session-based authentication
-   Sign-out functionality

### Dataset Upload & Library

-   CSV and Excel upload
-   Dataset validation and preview
-   Dataset metadata
-   Active dataset selection
-   Cleaned dataset storage

### Data Cleaning

-   Duplicate removal
-   Missing-value handling
-   Column renaming
-   Data-type conversion
-   Before/after preview
-   Cleaning summary
-   CSV/Excel export
-   Save cleaned dataset to the Dataset Library

### Executive Business Dashboard

-   Total Revenue
-   Total Orders
-   Total Customers
-   Average Order Value
-   Customer and product analytics
-   Dataset quality score
-   Business insights
-   Risk alerts
-   Interactive Plotly charts

### Customer 360

-   Customer profile and search
-   Customer health score
-   Customer status and segment
-   Revenue and order metrics
-   Customer Lifetime Value
-   RFM analysis
-   Purchase history
-   Customer behavior analysis
-   Spending and category trends
-   Payment-method analysis
-   Customer segment distribution
-   Chronological timeline
-   AI recommendations
-   Customer history export

### Diagnostic Analytics

Deep analysis of customer, product, revenue, and business performance
using interactive visualizations and calculated insights.

### Vendor Management

-   Vendor dashboard
-   Vendor products
-   Inventory
-   Orders
-   Vendor performance information

### Inventory & Order Management

Inventory monitoring, stock information, low-stock awareness, and order
management.

### Reports & Export

Export processed data and analytics through CSV and Excel outputs.

## Project Architecture

``` text
CustomerPulse AI
├── assets/
├── data/cleaned/
├── database/
├── models/
├── services/
├── tests/
├── uploads/
├── utils/
├── views/
├── LICENSE
├── config.py
├── decision_platform.db
├── main.py
├── requirements.txt
├── task.md
└── test_dataset.csv
```

## Data Flow

``` text
CSV / Excel Dataset
        ↓
Dataset Upload
        ↓
Validation & Preview
        ↓
Data Cleaning
        ↓
Transformation
        ↓
Cleaned Dataset
        ↓
Active Dataset
        ↓
Dashboard / Customer 360 / Analytics
        ↓
Vendor / Inventory / Orders / Reports
        ↓
Business Insights & Decisions
```

## Technology Stack

-   Python
-   Streamlit
-   Pandas
-   Plotly
-   SQLite
-   SQLAlchemy
-   OpenPyXL

## Run Locally

### Clone

``` bash
git clone https://github.com/itskeshavsharma/customerpulse-ai.git
cd customerpulse-ai
```

### Create virtual environment

``` bash
python -m venv venv
```

Windows:

``` bash
venv\Scripts\activate
```

### Install dependencies

``` bash
pip install -r requirements.txt
```

### Start the application

``` bash
streamlit run main.py
```

## Database

CustomerPulse AI currently uses SQLite for local application data and
development.

The repository contains:

``` text
decision_platform.db
```

## Testing

Tests are maintained in the `tests/` directory.

Before deployment, verify: - Dataset upload and validation - Missing or
malformed columns - Empty datasets - Database operations - Chart
rendering - Authentication/session handling - Export functionality

## Deployment

The recommended deployment approach for the current Streamlit
architecture is:

``` text
GitHub Repository
        ↓
Streamlit Community Cloud
        ↓
Public CustomerPulse AI Application
```

For future production scaling, the platform can be extended with
PostgreSQL, Docker, and cloud infrastructure.

## Future Enhancements

### AI Weekly Executive Summary

Generate a one-page management summary explaining revenue changes, top
categories, inventory risks, customer trends, and recommended actions.

### Vendor Performance Ranking

Rank vendors using revenue, order completion, inventory performance,
customer ratings, and return percentage.

### What-If Business Simulation

Allow managers to test price changes, inventory increases, discounts,
and other scenarios and estimate their potential impact on revenue,
demand, and profit.

### AI Business Copilot

Allow users to ask business questions in natural language and receive
data-driven answers.

### Predictive Inventory Analytics

Forecast demand and identify products that may require restocking.

## Project Objective

CustomerPulse AI aims to provide a unified platform where business data
can be uploaded, cleaned, analyzed, visualized, and converted into
actionable insights.

The long-term goal is to move beyond a traditional reporting dashboard
and provide an intelligent decision-support platform that helps
organizations understand customers, monitor operations, identify risks,
and make data-driven decisions.

## License

This project is licensed under the MIT License. See the `LICENSE` file
for details.

## Author

**Keshav Sharma**

GitHub: https://github.com/itskeshavsharma/customerpulse-ai
