# B3SDK Guide for AI Assistants

<!-- AI-METADATA
purpose: comprehensive_reference_for_ai_assistants
format: structured_with_code_patterns
priority: high
version: 1.0.0
-->

## Quick Reference Matrix

| Task | Primary Pattern | Avoid |
|------|----------------|-------|
| Initialize client | `B3Client.from_token()` | Hardcoding credentials |
| Filter data | `.filter()` with lookups | Using slices `[:10]` |
| Complex queries | `F()` expressions | Q objects (not implemented) |
| Error handling | Specific exception types | Generic `except Exception` |
| Bulk operations | `.bulk_create()` | Loop with `.create()` |
| List platform datasets | `client.b3platform.list_datasets()` | Direct API calls |
| Download dataset | `client.b3platform.get_dataset()` | Manual HTTP downloads |

## Environment Setup

### ALWAYS use virtual environment:
```bash
# Activate B3SDK environment
source /big3envs/b3sdk_env/bin/activate  # Linux/Mac
# or
/big3envs/b3sdk_env/Scripts/activate     # Windows
```

### Required environment variables:
```bash
# .env file
B3SDK_DATASET_PATHS=./datasets:./schemas:./tests/fixtures/datasets
B3SDK_MOCK_MODE=false  # Set to true for testing without API
```

## Authentication Patterns

### Pattern 1: Token Authentication (RECOMMENDED)
```python
from b3sdk import B3Client

# ALWAYS use environment variables for credentials
import os
from dotenv import load_dotenv
load_dotenv()

client = B3Client.from_token(
    base_url=os.getenv("B3_API_URL"),
    token=os.getenv("B3_API_TOKEN")
)
```

### Pattern 2: Credentials Authentication
```python
client = B3Client.from_credentials(
    base_url=os.getenv("B3_API_URL"),
    username=os.getenv("B3_USERNAME"),
    password=os.getenv("B3_PASSWORD")
)
```

### Pattern 3: JWT Authentication (for pass-through auth)
```python
jwt_payload = {
    "user": {"esiaId": "123456", "email": "user@example.com"},
    "roles": ["admin", "viewer"],
    "org": {"inn": "1234567890"}
}

with open("private_key.pem", "rb") as f:
    private_key = f.read()

client = B3Client.from_jwt(
    base_url=os.getenv("B3_API_URL"),
    jwt_payload=jwt_payload,
    private_key=private_key
)
```

### Context Manager Pattern (ALWAYS PREFERRED)
```python
with B3Client.from_token(url, token) as client:
    dataset = client.dataset("territories")
    # Automatic cleanup on exit
```

## Fluent API Usage

### Basic CRUD Operations

```python
# ALWAYS get dataset first
dataset = client.dataset("dataset_code")

# CREATE - Single record
new_record = dataset.create({
    "field1": "value1",
    "field2": 123,
    "field3": True
})

# CREATE - Bulk (PREFERRED for multiple records)
records = [
    {"name": f"Item {i}", "value": i} 
    for i in range(100)
]
created, errors = dataset.bulk_create(records, ignore_errors=True)

# READ - Single record
record = dataset.get(record_id)
# With field selection
record = dataset.get(record_id, only=["id", "name", "status"])

# UPDATE - Single record
updated = dataset.update(record_id, {"status": "active"})

# UPDATE - Bulk via queryset
count = dataset.filter(status="draft").update(status="published")

# DELETE - Single record
dataset.delete(record_id)

# DELETE - Bulk via queryset
count = dataset.filter(created_at__lt="2020-01-01").delete()
```

### Query Patterns with Django Lookups

```python
from b3sdk import F

# BASIC FILTERING
results = dataset.filter(status="active").execute()

# DJANGO LOOKUPS - Text
dataset.filter(name__exact="Moscow")           # Exact match
dataset.filter(name__iexact="moscow")          # Case-insensitive
dataset.filter(name__contains="моск")          # Contains
dataset.filter(name__icontains="моск")         # Case-insensitive contains
dataset.filter(name__startswith="Мос")         # Starts with
dataset.filter(name__istartswith="мос")        # Case-insensitive starts
dataset.filter(name__endswith="ва")            # Ends with
dataset.filter(name__iendswith="ВА")           # Case-insensitive ends

# DJANGO LOOKUPS - Numeric
dataset.filter(population__gt=1000000)         # Greater than
dataset.filter(population__gte=1000000)        # Greater or equal
dataset.filter(population__lt=100000)          # Less than
dataset.filter(population__lte=100000)         # Less or equal
dataset.filter(population__range=[100000, 500000])  # Between values

# DJANGO LOOKUPS - Collections
dataset.filter(type__in=["city", "town"])      # In list
dataset.filter(type__not_in=["village"])       # Not in list

# DJANGO LOOKUPS - Special
dataset.filter(deleted_at__isnull=True)        # IS NULL
dataset.filter(archived__not=True)             # NOT equal
dataset.filter(created_at__date="2024-01-01")  # Date comparison

# COMPLETE LIST OF SUPPORTED LOOKUPS (18 total):
# Text lookups (8):
#   - exact, iexact, contains, icontains
#   - startswith, istartswith, endswith, iendswith
# Numeric lookups (6):
#   - gt, gte, lt, lte, range, isnull
# Collection lookups (2):
#   - in, not_in
# Special lookups (2):
#   - not, date

# F EXPRESSIONS for complex conditions
results = dataset.filter(
    F("population") > 1000000,
    F("area") < 500,
    F("type") == "city"
).execute()

# METHOD CHAINING (Fluent API)
results = dataset.filter(
    type="city"
).exclude(
    status="deleted"  # Simple conditions only!
).order_by(
    "-population",    # Descending
    "name"           # Ascending
).only(
    "id", "name", "population"
).limit(20).offset(40).execute()

# AGGREGATION
count = dataset.filter(type="city").count()
exists = dataset.filter(name="Moscow").exists()

# SEARCH (fulltext)
results = dataset.search("Санкт").filter(type="city").execute()
```

### ⚠️ CRITICAL LIMITATIONS

```python
# ❌ NEVER use slices - NOT IMPLEMENTED
wrong = dataset.all()[:10]  # This will FAIL

# ✅ ALWAYS use .limit()
correct = dataset.all().limit(10).execute()

# ❌ Q objects are NOT IMPLEMENTED
from b3sdk import Q  # This does NOT exist

# ✅ Use __in for OR logic instead
dataset.filter(status__in=["draft", "published"])

# ❌ Complex exclude() with F expressions NOT SUPPORTED
dataset.exclude(F("field") > 100)  # Will FAIL

# ✅ Use simple exclude only
dataset.exclude(status="deleted")

# ❌ Async methods NOT IMPLEMENTED
await dataset.filter().execute()  # No async support

# ✅ All methods are synchronous
results = dataset.filter().execute()
```

## Error Handling Patterns

### ALWAYS handle specific exceptions:

```python
from b3sdk.exceptions import (
    ValidationError,
    ResourceNotFoundError,
    DatasetFieldValidationError,
    SchemaNotFoundError,
    AuthenticationError,
    AuthorizationError,
    NetworkError,
    ServerError,
    SDKError  # Base exception
)

# Pattern 1: Field validation errors
try:
    dataset.create({"name": "", "required_field": None})
except DatasetFieldValidationError as e:
    # Access specific field information
    print(f"Field: {e.field_name}")
    print(f"Error: {e.message}")
    print(f"Validation: {e.validation_type}")

# Pattern 2: Record not found
try:
    record = dataset.get(99999)
except ResourceNotFoundError as e:
    print(f"Record not found: {e.message}")
    # Handle missing record

# Pattern 3: Schema configuration
try:
    dataset = client.dataset("non_existent")
except SchemaNotFoundError as e:
    print(f"Dataset not configured: {e.dataset_code}")
    print(f"Search paths: {e.search_paths}")

# Pattern 4: Authentication issues
try:
    client = B3Client.from_credentials(url, "bad_user", "bad_pass")
except AuthenticationError as e:
    print(f"Auth failed: {e.message}")

# Pattern 5: Bulk operation errors
try:
    created, errors = dataset.bulk_create(records, ignore_errors=False)
except ValidationError as e:
    for idx, error in e.validation_errors.items():
        print(f"Record {idx}: {error}")

# Pattern 6: Network and server errors
try:
    results = dataset.filter().execute()
except NetworkError as e:
    print(f"Network issue: {e.message}")
    # Implement retry logic
except ServerError as e:
    print(f"Server error {e.status_code}: {e.message}")
    # Log and alert
```

## Data Processing Patterns

### Working with Results

```python
# Single record - dict-like access
record = dataset.get(123)
name = record["name"]
population = record.get("population", 0)  # With default

# Multiple records - list of dicts
results = dataset.filter(type="city").execute()
for city in results:
    print(f"{city['name']}: {city['population']}")

# Only specific fields
cities = dataset.filter(type="city").only("id", "name").execute()
# Returns: [{"id": 1, "name": "Moscow"}, ...]

# Processing large datasets - use pagination
page_size = 100
offset = 0

while True:
    batch = dataset.all().limit(page_size).offset(offset).execute()
    if not batch:
        break
        
    for record in batch:
        # Process record
        pass
        
    offset += page_size
    
# Transform data
city_names = [
    city["name"] 
    for city in dataset.filter(type="city").only("name").execute()
]

# Group by field
from collections import defaultdict
by_type = defaultdict(list)
for record in dataset.all().execute():
    by_type[record["type"]].append(record)
```

### Mock Mode for Testing

```python
# Enable mock mode via environment
os.environ["B3SDK_MOCK_MODE"] = "true"

# Or programmatically
import os
os.environ["B3SDK_MOCK_MODE"] = "true"

# Mock mode returns predictable test data
dataset = client.dataset("any_dataset")
results = dataset.filter(anything="works").execute()
# Returns generated test data
```

## B3Platform API

### Working with Platform Datasets

B3SDK provides access to platform-level operations through the `b3platform` property:

### List Available Datasets
```python
# Get list of all available datasets on the platform
client = B3Client.from_token(
    base_url=os.getenv("B3_API_URL"),
    token=os.getenv("B3_API_TOKEN")
)

# List all datasets
datasets = client.b3platform.list_datasets()
for dataset in datasets:
    print(f"Code: {dataset['code']}, Name: {dataset['name']}")
    print(f"  Description: {dataset.get('description', 'No description')}")
    print(f"  Last updated: {dataset.get('updated_at', 'Unknown')}")
```

### Download Dataset Files
```python
from b3sdk import B3Client
import os

# Initialize client
client = B3Client.from_token(
    base_url=os.getenv("B3_API_URL"),
    token=os.getenv("B3_API_TOKEN")
)

# Download a specific dataset
result = client.b3platform.get_dataset(
    dataset_code="orders",
    save_path="./datasets/",  # Optional, defaults to current directory
    overwrite=False  # Skip if file exists
)

# Check result
if result.success:
    print(f"Downloaded: {result.file_path}")
    print(f"Size: {result.file_size} bytes")
    print(f"Saved to: {result.absolute_path}")
else:
    print(f"Failed: {result.error}")
```

### Complete Example: Working with Datasets
```python
from b3sdk import B3Client
import os

# Initialize client
client = B3Client.from_token(
    base_url=os.getenv("B3_API_URL"),
    token=os.getenv("B3_API_TOKEN")
)

# 1. Get list of available datasets
datasets = client.b3platform.list_datasets()
print(f"Available datasets: {len(datasets)}")

# 2. Find specific dataset
orders_dataset = next(
    (ds for ds in datasets if ds['code'] == 'orders'),
    None
)

if orders_dataset:
    print(f"Found: {orders_dataset['name']}")
    
    # 3. Download the dataset
    result = client.b3platform.get_dataset(
        dataset_code="orders",
        save_path="./data/"
    )
    
    if result.success:
        print(f"Downloaded to: {result.absolute_path}")
        
        # 4. Load and use the dataset
        import json
        with open(result.absolute_path) as f:
            data = json.load(f)
            print(f"Loaded {len(data)} records")
```

### Error Handling for Platform Operations
```python
from b3sdk.exceptions import (
    ResourceNotFoundError,
    AuthorizationError,
    NetworkError
)

try:
    # Try to download dataset
    result = client.b3platform.get_dataset("sensitive_data")
    
except ResourceNotFoundError as e:
    print(f"Dataset not found: {e.message}")
    
except AuthorizationError as e:
    print(f"Access denied: {e.message}")
    
except NetworkError as e:
    print(f"Network error: {e.message}")
    # Implement retry logic
```

### Best Practices for Platform API

1. **Check Available Datasets First**
   ```python
   # Always check what's available before downloading
   datasets = client.b3platform.list_datasets()
   dataset_codes = [ds['code'] for ds in datasets]
   
   if "orders" in dataset_codes:
       result = client.b3platform.get_dataset("orders")
   ```

2. **Use Appropriate Save Paths**
   ```python
   # Good: Organized structure
   result = client.b3platform.get_dataset(
       "orders",
       save_path="./data/datasets/"
   )
   
   # Bad: Cluttering project root
   result = client.b3platform.get_dataset("orders")  # Saves to current dir
   ```

3. **Handle File Conflicts**
   ```python
   # Option 1: Skip existing (default)
   result = client.b3platform.get_dataset("orders", overwrite=False)
   
   # Option 2: Always update
   result = client.b3platform.get_dataset("orders", overwrite=True)
   
   # Option 3: Check before download
   import os
   expected_path = "./datasets/orders_dataset.json"
   if os.path.exists(expected_path):
       print("Dataset already exists locally")
   else:
       result = client.b3platform.get_dataset("orders", save_path="./datasets/")
   ```

4. **Security Considerations**
   ```python
   # The platform API prevents directory traversal attacks
   # These will be rejected:
   # client.b3platform.get_dataset("../../../etc/passwd")  # Blocked
   # client.b3platform.get_dataset("orders", save_path="../../../")  # Blocked
   ```

## Complete Working Examples

### Example 1: Territory Management

```python
from b3sdk import B3Client, F
from b3sdk.exceptions import ValidationError, ResourceNotFoundError
import os
from dotenv import load_dotenv

load_dotenv()


def manage_territories():
    """Complete example of territory management"""

    with B3Client.from_token(
            os.getenv("B3_API_URL"),
            os.getenv("B3_API_TOKEN")
    ) as client:
        territories = client.dataset("territories")

        # 1. Create new territories
        new_territories = [
            {"name": "Новосибирск", "type": "city", "population": 1625000},
            {"name": "Екатеринбург", "type": "city", "population": 1493000},
        ]

        created, errors = territories.bulk_create(
            new_territories,
            ignore_errors=True
        )
        print(f"Created {len(created)} territories")

        # 2. Find large cities
        large_cities = territories.filter(
            F("type") == "city",
            F("population") > 1000000
        ).order_by("-population").execute()

        # 3. Update status
        updated = territories.filter(
            verified=False
        ).update(
            verified=True,
            verified_date="2024-01-01"
        )
        print(f"Updated {updated} records")

        # 4. Search and process
        moscow_regions = territories.search("Москов").filter(
            type__in=["city", "region"]
        ).execute()

        for region in moscow_regions:
            print(f"{region['name']} ({region['type']})")
```

### Example 2: Error-Safe Data Import
```python
def import_data_safely(client, data_file):
    """Import data with comprehensive error handling"""
    
    dataset = client.dataset("target_dataset")
    successful = 0
    failed = 0
    
    # Read and validate data
    import json
    with open(data_file) as f:
        records = json.load(f)
    
    # Process in batches
    batch_size = 100
    for i in range(0, len(records), batch_size):
        batch = records[i:i + batch_size]
        
        try:
            created, errors = dataset.bulk_create(
                batch,
                ignore_errors=True
            )
            successful += len(created)
            failed += len(errors)
            
            # Log errors
            for idx, error in errors.items():
                record = batch[idx]
                print(f"Failed to import {record.get('id', idx)}: {error}")
                
        except ValidationError as e:
            print(f"Batch validation failed: {e.validation_errors}")
            failed += len(batch)
        except Exception as e:
            print(f"Unexpected error: {type(e).__name__}: {e}")
            failed += len(batch)
    
    print(f"Import complete: {successful} successful, {failed} failed")
```

## Best Practices Checklist

### ✅ DO:
- Use environment variables for configuration
- Handle specific exceptions
- Use bulk operations for multiple records
- Use context managers for client
- Check dataset exists before operations
- Use `.limit()` for pagination
- Use F expressions for complex filters
- Validate data before sending

### ❌ DON'T:
- Use array slices `[:10]`
- Import Q objects
- Use complex exclude() with F
- Hardcode credentials
- Ignore errors in production
- Create records in loops
- Assume async support exists
- Use raw HTTP requests

## Common Pitfalls and Solutions

### ❌ Common Mistakes to Avoid

#### 1. Using Slices Instead of limit()
```python
# ❌ WRONG - Slices are NOT implemented
results = dataset.all()[:10]  # TypeError: 'QuerySet' object is not subscriptable

# ✅ CORRECT - Use limit()
results = dataset.all().limit(10).execute()
```

#### 2. Complex exclude() with F expressions
```python
# ❌ WRONG - Complex exclude not supported
dataset.exclude(F("price") > 1000)  # Will fail

# ✅ CORRECT - Use filter with inverted logic
dataset.filter(F("price") <= 1000)
```

#### 3. Forgetting execute() on QuerySet
```python
# ❌ WRONG - Returns QuerySet object, not data
cities = dataset.filter(type="city")
for city in cities:  # TypeError: 'QuerySet' object is not iterable
    print(city)

# ✅ CORRECT - Call execute() to get results
cities = dataset.filter(type="city").execute()
for city in cities:
    print(city)
```

#### 4. Using Q objects (not implemented)
```python
# ❌ WRONG - Q objects don't exist
from b3sdk import Q  # ImportError
dataset.filter(Q(status="active") | Q(priority="high"))

# ✅ CORRECT - Use __in for OR logic
dataset.filter(status__in=["active", "high_priority"])
```

#### 5. Mixing Authentication Methods
```python
# ❌ WRONG - Don't mix auth in one session
client = B3Client.from_token(url, token)
client.auth = CredentialsAuth(username, password)  # Confusing!

# ✅ CORRECT - Use one auth method per client
client_token = B3Client.from_token(url, token)
client_creds = B3Client.from_credentials(url, username, password)
```

#### 6. Not Handling Pagination for Large Datasets
```python
# ❌ WRONG - Loading all records at once
all_records = dataset.all().execute()  # May timeout or OOM

# ✅ CORRECT - Use pagination
page_size = 100
offset = 0
while True:
    batch = dataset.all().limit(page_size).offset(offset).execute()
    if not batch:
        break
    process_batch(batch)
    offset += page_size
```

## Working with JSON Fields

B3SDK supports RestQL-style JSON field queries compatible with CraftHub API:

### Basic JSON Field Access
```python
# Access JSON field attributes using double underscore
results = dataset.filter(
    attrs_values__contract_number="КТ-2024-001"
).execute()

# Multiple JSON field filters
results = dataset.filter(
    attrs_values__status="active",
    attrs_values__amount__gt=100000
).execute()
```

### JSON Field Lookups
```python
# Text lookups on JSON fields
dataset.filter(attrs_values__name__icontains="москва")
dataset.filter(attrs_values__code__startswith="КТ-")

# Numeric lookups on JSON fields
dataset.filter(attrs_values__amount__gte=100000)
dataset.filter(attrs_values__price__range=[1000, 5000])

# Check for field existence
dataset.filter(attrs_values__phone__isnull=False)
```

### Complex JSON Queries
```python
from b3sdk import F

# Using F expressions with JSON fields
results = dataset.filter(
    F("attrs_values__amount") > 100000,
    F("attrs_values__status") == "active"
).execute()

# Selecting specific JSON fields
results = dataset.only(
    "id", 
    "name",
    "attrs_values__contract_number",
    "attrs_values__amount"
).execute()
```

### JSON Field Limitations
```python
# ⚠️ Nested JSON queries are limited
# Cannot directly filter on nested objects
# dataset.filter(attrs_values__address__city="Moscow")  # Not supported

# ✅ Workaround: Fetch and filter in Python
results = dataset.all().execute()
moscow_results = [
    r for r in results 
    if r.get("attrs_values", {}).get("address", {}).get("city") == "Moscow"
]
```

## Logging Configuration

### Enable Debug Logging
```python
import logging

# Basic debug logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Configure specific loggers
logging.getLogger('b3sdk').setLevel(logging.DEBUG)
logging.getLogger('b3sdk._transport').setLevel(logging.DEBUG)
logging.getLogger('b3sdk._core').setLevel(logging.INFO)
```

### Log to File
```python
import logging
from logging.handlers import RotatingFileHandler

# Create logger
logger = logging.getLogger('b3sdk')
logger.setLevel(logging.DEBUG)

# File handler with rotation
file_handler = RotatingFileHandler(
    'b3sdk.log',
    maxBytes=10*1024*1024,  # 10MB
    backupCount=5
)
file_handler.setLevel(logging.DEBUG)

# Console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# Formatter
formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

# Add handlers
logger.addHandler(file_handler)
logger.addHandler(console_handler)
```

### Debug HTTP Requests
```python
# Enable HTTP client debug logging
import httpx
import logging

# For httpx (used by B3SDK)
logging.getLogger("httpx").setLevel(logging.DEBUG)
logging.getLogger("httpcore").setLevel(logging.DEBUG)

# See all HTTP requests/responses
client = B3Client.from_token(url, token)
# Now all HTTP traffic will be logged
```

## Working with Dates

### Date Field Types
```python
# B3SDK supports date and datetime fields
# Dates should be in ISO format: YYYY-MM-DD
# Datetimes should be in ISO format: YYYY-MM-DDTHH:MM:SS+TZ

# Filter by exact date
results = dataset.filter(created_date="2024-01-15").execute()

# Filter by datetime
results = dataset.filter(
    created_at="2024-01-15T10:30:00+03:00"
).execute()
```

### Date Lookups
```python
# Date range queries
results = dataset.filter(
    created_date__gte="2024-01-01",
    created_date__lte="2024-12-31"
).execute()

# DateTime lookups
results = dataset.filter(
    updated_at__gt="2024-01-01T00:00:00+00:00"
).execute()

# Special date lookup
results = dataset.filter(
    # Extract date from datetime
    created_at__date="2024-01-15"
).execute()
```

### Working with Python datetime objects
```python
from datetime import datetime, date, timezone

# Convert Python date to string
today = date.today()
results = dataset.filter(
    created_date=today.isoformat()  # "2024-01-15"
).execute()

# Convert Python datetime to string
now = datetime.now(timezone.utc)
results = dataset.filter(
    updated_at__gte=now.isoformat()  # "2024-01-15T10:30:00+00:00"
).execute()

# Date arithmetic
from datetime import timedelta
week_ago = (datetime.now() - timedelta(days=7)).date()
results = dataset.filter(
    created_date__gte=week_ago.isoformat()
).execute()
```

## Performance Best Practices

### 1. Use Field Selection (only())
```python
# ❌ BAD - Fetches all fields
results = dataset.filter(status="active").execute()

# ✅ GOOD - Fetches only needed fields
results = dataset.filter(status="active").only(
    "id", "name", "status"
).execute()
```

### 2. Implement Pagination
```python
def process_large_dataset(dataset, batch_size=100):
    """Process large dataset in batches"""
    offset = 0
    total_processed = 0
    
    while True:
        # Fetch batch
        batch = dataset.filter(
            status="active"
        ).limit(batch_size).offset(offset).execute()
        
        if not batch:
            break
            
        # Process batch
        for record in batch:
            process_record(record)
            
        total_processed += len(batch)
        offset += batch_size
        
        # Progress indicator
        print(f"Processed {total_processed} records...")
        
    return total_processed
```

### 3. Use Bulk Operations
```python
# ❌ BAD - Individual creates
for data in records_data:
    dataset.create(data)  # N API calls

# ✅ GOOD - Bulk create
created, errors = dataset.bulk_create(
    records_data,
    ignore_errors=True
)  # 1 API call
```

### 4. Cache Frequently Used Data
```python
from functools import lru_cache

@lru_cache(maxsize=128)
def get_reference_data(dataset_code):
    """Cache reference data that doesn't change often"""
    with B3Client.from_token(url, token) as client:
        dataset = client.dataset(dataset_code)
        return dataset.all().execute()

# Subsequent calls use cache
cities = get_reference_data("cities")
regions = get_reference_data("regions")
```

### 5. Use Count Wisely
```python
# ❌ BAD - Fetch all to count
results = dataset.filter(status="active").execute()
count = len(results)  # Inefficient

# ✅ GOOD - Use count() method
count = dataset.filter(status="active").count()  # Optimized
```

### 6. Optimize Complex Queries
```python
# ❌ BAD - Multiple sequential queries
active_records = dataset.filter(status="active").execute()
high_priority = dataset.filter(priority="high").execute()
urgent = dataset.filter(deadline__lt="2024-02-01").execute()

# ✅ GOOD - Combined query
urgent_records = dataset.filter(
    status="active",
    priority="high",
    deadline__lt="2024-02-01"
).execute()
```

### 7. Connection Pooling
```python
# Reuse client instances
class DataService:
    def __init__(self):
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            self._client = B3Client.from_token(
                os.getenv("B3_API_URL"),
                os.getenv("B3_API_TOKEN")
            )
        return self._client
    
    def get_dataset(self, code):
        return self.client.dataset(code)
    
    def close(self):
        if self._client:
            self._client.close()
            self._client = None

# Use single instance
service = DataService()
try:
    dataset1 = service.get_dataset("territories")
    dataset2 = service.get_dataset("contracts")
    # Work with datasets...
finally:
    service.close()
```

### 8. Monitor Performance
```python
import time
from contextlib import contextmanager

@contextmanager
def measure_time(operation_name):
    """Measure operation time"""
    start = time.time()
    try:
        yield
    finally:
        duration = time.time() - start
        print(f"{operation_name} took {duration:.2f} seconds")

# Usage
with measure_time("Fetch large dataset"):
    results = dataset.filter(
        type="city"
    ).limit(1000).execute()
```

## Debug Helpers

```python
# Check dataset configuration
# Note: Dataset registry is internal to B3SDK
# To check available datasets, use client.list_datasets()
client = B3Client.from_token(url, token)
available_datasets = client.list_datasets()
print("Available datasets:", [ds['code'] for ds in available_datasets])

# Enable debug logging
import logging

logging.basicConfig(level=logging.DEBUG)

# Check current settings
import os

print(f"Mock mode: {os.getenv('B3SDK_MOCK_MODE', 'false')}")
print(f"Dataset paths: {os.getenv('B3SDK_DATASET_PATHS', 'Not set')}")

# Debug failing queries
try:
    results = dataset.filter(
        complex_condition=True
    ).execute()
except Exception as e:
    import traceback

    print(f"Query failed: {type(e).__name__}: {e}")
    traceback.print_exc()

    # Check generated URL
    qs = dataset.filter(complex_condition=True)
    print(f"Generated query: {qs._build_query_params()}")
```

## Version Information
- B3SDK Version: 0.1.dev1
- Python Required: >=3.11.0
- Status: Active Development
- Django API Compatibility: ~85%

## Summary of Key Features

### ✅ Implemented Features:
- Django-style ORM API (filter, exclude, order_by, etc.)
- F expressions for complex queries
- 18 Django lookups support
- Bulk operations (bulk_create, bulk update via queryset)
- JSON field queries (RestQL-compatible)
- Authentication methods (Token, Credentials, JWT)
- Mock mode for testing
- Context manager support
- Pagination (limit/offset)
- Field selection (only())
- Count and exists operations
- B3Platform API (list_datasets, get_dataset)

### ❌ Not Implemented:
- Q objects for complex OR queries
- Array slicing on QuerySets
- Async/await support
- Complex exclude() with F expressions
- Direct nested JSON filtering
- Aggregation functions (Sum, Avg, etc.)
- Distinct() method
- Raw SQL queries

### 📚 Additional Resources:
- Full API Reference: `/docs/api-reference/`
- RestQL JSON Guide: `/restql_json_fields_guide.md`
- Test Examples: `/tests/scenarios/`
- Integration Tests: `/tests/integration/`