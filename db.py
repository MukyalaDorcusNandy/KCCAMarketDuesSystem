import pyodbc

def get_connection():
    conn = pyodbc.connect(
        'DRIVER={SQL Server};'
        'SERVER=DESKTOP-2F5O9FE;'  
        'DATABASE=kcca_market_dues;'
        'Trusted_Connection=yes;'
    )
    return conn