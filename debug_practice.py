import pandas as pd


# Create a small sample DataFrame

customers = pd.DataFrame({
    "customer_id": [101, 102, 103],
    "customer_state": ["SP", "RJ", "MH"]
})

# Display the customer state column

print(customers['customer_state'])

