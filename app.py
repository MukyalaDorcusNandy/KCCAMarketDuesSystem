from flask import Flask, render_template, request, redirect, url_for, session
from db import get_connection

app = Flask(__name__)
app.secret_key = 'kcca_secret_key'

# ─────────────────────────────
# LOGIN
# ─────────────────────────────
@app.route('/', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM users WHERE username=? AND password_hash=? AND is_active=1",
            (username, password)
        )
        user = cursor.fetchone()
        conn.close()

        if user:
            session['user_id']   = user.user_id
            session['full_name'] = user.full_name
            session['role']      = user.role
            return redirect(url_for('dashboard'))
        else:
            error = 'Invalid username or password'

    return render_template('login.html', error=error)


# ─────────────────────────────
# DASHBOARD
# ─────────────────────────────
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_connection()
    cursor = conn.cursor()

    # Total sellers
    cursor.execute("SELECT COUNT(*) FROM sellers WHERE registration_status='Approved'")
    total_sellers = cursor.fetchone()[0]

    # Total collections today
    cursor.execute("SELECT ISNULL(SUM(amount_paid), 0) FROM payments WHERE payment_date = CAST(GETDATE() AS DATE)")
    total_today = cursor.fetchone()[0]

    # Pending registrations
    cursor.execute("SELECT COUNT(*) FROM sellers WHERE registration_status='Pending'")
    pending = cursor.fetchone()[0]

    # Total payments today
    cursor.execute("SELECT COUNT(*) FROM payments WHERE payment_date = CAST(GETDATE() AS DATE)")
    payments_today = cursor.fetchone()[0]

    # Recent 5 payments (Admin)
    cursor.execute("""
        SELECT TOP 5 s.full_name AS seller_name, s.stall_number,
               p.amount_paid, p.payment_status, p.payment_time,
               u.full_name AS collected_by
        FROM payments p
        JOIN sellers s ON p.seller_id = s.seller_id
        JOIN users   u ON p.collected_by = u.user_id
        WHERE p.payment_date = CAST(GETDATE() AS DATE)
        ORDER BY p.created_at DESC
    """)
    recent_payments = cursor.fetchall()

    # Top collector today (Admin)
    cursor.execute("""
        SELECT TOP 1 u.full_name, SUM(p.amount_paid) AS total
        FROM payments p
        JOIN users u ON p.collected_by = u.user_id
        WHERE p.payment_date = CAST(GETDATE() AS DATE)
        GROUP BY u.full_name
        ORDER BY total DESC
    """)
    top_collector = cursor.fetchone()

    # Tax Collector: their collections today
    cursor.execute("""
        SELECT ISNULL(SUM(amount_paid), 0), COUNT(*)
        FROM payments
        WHERE payment_date = CAST(GETDATE() AS DATE)
        AND collected_by = ?
    """, (session['user_id'],))
    row = cursor.fetchone()
    my_today_total = row[0]
    my_today_count = row[1]

    # Tax Collector: last seller served
    cursor.execute("""
        SELECT TOP 1 s.full_name, s.stall_number, p.amount_paid, p.payment_time
        FROM payments p
        JOIN sellers s ON p.seller_id = s.seller_id
        WHERE p.collected_by = ?
        ORDER BY p.created_at DESC
    """, (session['user_id'],))
    last_seller = cursor.fetchone()

    # Last 7 days collections (for bar chart)
    cursor.execute("""
        SELECT CAST(payment_date AS NVARCHAR), ISNULL(SUM(amount_paid), 0)
        FROM payments
        WHERE payment_date >= CAST(DATEADD(DAY, -6, GETDATE()) AS DATE)
        GROUP BY CAST(payment_date AS NVARCHAR)
        ORDER BY CAST(payment_date AS NVARCHAR)
    """)
    chart_rows = cursor.fetchall()
    chart_labels = [r[0] for r in chart_rows]
    chart_values = [float(r[1]) for r in chart_rows]

    # Collections by market (for pie chart)
    cursor.execute("""
        SELECT ISNULL(s.market_zone, 'Unknown'), ISNULL(SUM(p.amount_paid), 0)
        FROM payments p
        JOIN sellers s ON p.seller_id = s.seller_id
        WHERE p.payment_date >= CAST(DATEADD(DAY, -30, GETDATE()) AS DATE)
        GROUP BY s.market_zone
    """)
    market_rows   = cursor.fetchall()
    market_labels = [r[0] for r in market_rows]
    market_values = [float(r[1]) for r in market_rows]

    # Tax Collector: last 7 days personal collections
    cursor.execute("""
        SELECT CAST(payment_date AS NVARCHAR), ISNULL(SUM(amount_paid), 0)
        FROM payments
        WHERE collected_by = ?
        AND payment_date >= CAST(DATEADD(DAY, -6, GETDATE()) AS DATE)
        GROUP BY CAST(payment_date AS NVARCHAR)
        ORDER BY CAST(payment_date AS NVARCHAR)
    """, (session['user_id'],))
    my_chart_rows   = cursor.fetchall()
    my_chart_labels = [r[0] for r in my_chart_rows]
    my_chart_values = [float(r[1]) for r in my_chart_rows]

    conn.close()

    return render_template('dashboard.html',
        total_sellers=total_sellers,
        total_today=total_today,
        pending=pending,
        payments_today=payments_today,
        recent_payments=recent_payments,
        top_collector=top_collector,
        my_today_total=my_today_total,
        my_today_count=my_today_count,
        last_seller=last_seller,
        chart_labels=chart_labels,
        chart_values=chart_values,
        market_labels=market_labels,
        market_values=market_values,
        my_chart_labels=my_chart_labels,
        my_chart_values=my_chart_values
    )


# ─────────────────────────────
# LOGOUT
# ─────────────────────────────
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ─────────────────────────────
# MANAGE SELLERS
# ─────────────────────────────
@app.route('/sellers')
def sellers():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'Admin':
        return redirect(url_for('dashboard'))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT s.seller_id, s.full_name, s.stall_number, s.market_zone,
               s.goods_type, s.dues_amount, s.registration_status,
               s.is_active, s.registered_at, u.full_name AS registered_by
        FROM sellers s
        LEFT JOIN users u ON s.registered_by = u.user_id
        ORDER BY s.registered_at DESC
    """)
    all_sellers = cursor.fetchall()
    conn.close()

    return render_template('sellers.html', sellers=all_sellers)


# ─────────────────────────────
# ADD SELLER
# ─────────────────────────────
@app.route('/add_seller', methods=['GET', 'POST'])
def add_seller():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'Admin':
        return redirect(url_for('dashboard'))

    error = None
    success = None

    # Load active markets for dropdown
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT market_id, market_name FROM markets WHERE is_active=1 ORDER BY market_name")
    market_list = cursor.fetchall()
    cursor.execute("SELECT rate_id, category_name, daily_rate FROM dues_rates WHERE is_active=1 ORDER BY category_name")
    rates_list = cursor.fetchall()
    conn.close()

    if request.method == 'POST':
        full_name    = request.form['full_name']
        nin          = request.form['nin']
        phone        = request.form['phone']
        stall_number = request.form['stall_number']
        market_id    = request.form['market_id']
        rate_id      = request.form['rate_id']
        dues_amount  = request.form['dues_amount']

        try:
            conn = get_connection()
            cursor = conn.cursor()

            # Check if stall already exists
            cursor.execute("SELECT full_name FROM sellers WHERE stall_number = ?", (stall_number,))
            existing = cursor.fetchone()
            if existing:
                conn.close()
                error = f"Stall {stall_number} is already assigned to {existing.full_name}. Please use a different stall number."
            else:
                cursor.execute("""
                    INSERT INTO sellers 
                    (full_name, nin, phone, stall_number, market_zone, market_id,
                     goods_type, dues_amount, registration_status, registered_by)
                    VALUES (?, ?, ?, ?, (SELECT market_name FROM markets WHERE market_id=?),
                            ?, (SELECT category_name FROM dues_rates WHERE rate_id=?), ?, 'Approved', ?)
                """, (full_name, nin, phone, stall_number, market_id,
                      market_id, rate_id, dues_amount, session['user_id']))
                conn.commit()
                conn.close()
                success = 'Seller registered successfully!'
        except Exception as e:
            error = f'An unexpected error occurred. Please try again.'

    return render_template('add_seller.html', error=error, success=success, markets=market_list, rates=rates_list)

# ─────────────────────────────
# PENDING APPROVALS
# ─────────────────────────────
@app.route('/pending')
def pending():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT s.seller_id, s.full_name, s.nin, s.phone,
               s.stall_number, s.market_zone, s.goods_type,
               s.dues_amount, s.registered_at,
               u.full_name AS flagged_by
        FROM sellers s
        LEFT JOIN users u ON s.flagged_by = u.user_id
        WHERE s.registration_status = 'Pending'
        ORDER BY s.registered_at DESC
    """)
    pending_sellers = cursor.fetchall()
    conn.close()
    return render_template('pending.html', sellers=pending_sellers)


# ─────────────────────────────
# APPROVE SELLER
# ─────────────────────────────
@app.route('/approve_seller/<int:seller_id>')
def approve_seller(seller_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE sellers 
        SET registration_status = 'Approved',
            registered_by = ?
        WHERE seller_id = ?
    """, (session['user_id'], seller_id))
    conn.commit()
    conn.close()
    return redirect(url_for('pending'))


# ─────────────────────────────
# REJECT SELLER
# ─────────────────────────────
@app.route('/reject_seller/<int:seller_id>')
def reject_seller(seller_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE sellers
        SET registration_status = 'Rejected'
        WHERE seller_id = ?
    """, (seller_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('pending'))

# ─────────────────────────────
# SEARCH SELLER
# ─────────────────────────────
@app.route('/search_seller', methods=['GET', 'POST'])
def search_seller():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    seller = None
    not_found = False
    search_query = ''

    if request.method == 'POST':
        search_query = request.form['search_query']

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM sellers
            WHERE (full_name LIKE ? OR stall_number LIKE ?)
            AND registration_status = 'Approved'
        """, (f'%{search_query}%', f'%{search_query}%'))
        seller = cursor.fetchone()
        conn.close()

        if not seller:
            not_found = True

    return render_template('search_seller.html',
        seller=seller,
        not_found=not_found,
        search_query=search_query
    )


# ─────────────────────────────
# FLAG UNREGISTERED SELLER
# ─────────────────────────────
@app.route('/flag_seller', methods=['GET', 'POST'])
def flag_seller():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    error = None
    success = None

    # Load active markets for dropdown
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT market_id, market_name FROM markets WHERE is_active=1 ORDER BY market_name")
    market_list = cursor.fetchall()
    cursor.execute("SELECT rate_id, category_name, daily_rate FROM dues_rates WHERE is_active=1 ORDER BY category_name")
    rates_list = cursor.fetchall()
    conn.close()

    if request.method == 'POST':
        full_name    = request.form['full_name']
        nin          = request.form['nin']
        phone        = request.form['phone']
        stall_number = request.form['stall_number']
        market_id    = request.form['market_id']
        rate_id      = request.form['rate_id']
        dues_amount  = request.form['dues_amount']

        try:
            conn = get_connection()
            cursor = conn.cursor()

            # Check if stall already exists
            cursor.execute("SELECT full_name FROM sellers WHERE stall_number = ?", (stall_number,))
            existing = cursor.fetchone()
            if existing:
                conn.close()
                error = f"Stall {stall_number} is already assigned to {existing.full_name}. Please use a different stall number."
            else:
                cursor.execute("""
                    INSERT INTO sellers
                    (full_name, nin, phone, stall_number, market_zone, market_id,
                     goods_type, dues_amount, registration_status, flagged_by)
                    VALUES (?, ?, ?, ?, (SELECT market_name FROM markets WHERE market_id=?),
                            ?, (SELECT category_name FROM dues_rates WHERE rate_id=?), ?, 'Pending', ?)
                """, (full_name, nin, phone, stall_number, market_id,
                      market_id, rate_id, dues_amount, session['user_id']))
                conn.commit()
                conn.close()
                success = f'{full_name} has been flagged for Admin approval!'
        except Exception as e:
            error = f'An unexpected error occurred. Please try again.'

    return render_template('flag_seller.html', error=error, success=success, markets=market_list, rates=rates_list)

# ─────────────────────────────
# MANAGE USERS
# ─────────────────────────────
@app.route('/users', methods=['GET', 'POST'])
def users():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'Admin':
        return redirect(url_for('dashboard'))

    error = None
    success = None

    if request.method == 'POST':
        full_name = request.form['full_name']
        username  = request.form['username']
        password  = request.form['password']
        role      = request.form['role']
        phone     = request.form['phone']

        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO users (full_name, username, password_hash, role, phone)
                VALUES (?, ?, ?, ?, ?)
            """, (full_name, username, password, role, phone))
            conn.commit()
            conn.close()
            success = f"User '{full_name}' created successfully!"
        except Exception as e:
            error = f'Error: {str(e)}'

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users ORDER BY created_at DESC")
    all_users = cursor.fetchall()
    conn.close()

    return render_template('users.html', users=all_users, success=success, error=error)


# ─────────────────────────────
# TOGGLE USER ACTIVE/INACTIVE
# ─────────────────────────────
@app.route('/toggle_user/<int:user_id>')
def toggle_user(user_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'Admin':
        return redirect(url_for('dashboard'))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE users
        SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END
        WHERE user_id = ?
    """, (user_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('users'))


    # ─────────────────────────────
# RECORD PAYMENT
# ─────────────────────────────
@app.route('/record_payment', methods=['GET', 'POST'])
def record_payment():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    seller = None
    success = None
    error = None
    seller_id = request.args.get('seller_id')

    if seller_id:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sellers WHERE seller_id=?", (seller_id,))
        seller = cursor.fetchone()
        conn.close()

    if request.method == 'POST':
        seller_id    = request.form['seller_id']
        amount_paid  = request.form['amount_paid']
        payment_status = request.form['payment_status']
        notes        = request.form['notes']

        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO payments
                (seller_id, amount_paid, payment_status, collected_by, notes)
                VALUES (?, ?, ?, ?, ?)
            """, (seller_id, amount_paid, payment_status,
                  session['user_id'], notes))
            conn.commit()

            # Get the payment id just inserted
            cursor.execute("SELECT MAX(payment_id) FROM payments WHERE seller_id=?", (seller_id,))
            payment_id = cursor.fetchone()[0]

            # Auto insert receipt
            cursor.execute("""
                INSERT INTO receipts (payment_id, seller_id, amount, issued_by)
                VALUES (?, ?, ?, ?)
            """, (payment_id, seller_id, amount_paid, session['user_id']))
            conn.commit()
            conn.close()

            success = 'Payment recorded and receipt issued successfully!'

        except Exception as e:
            error = f'Error: {str(e)}'

    return render_template('record_payment.html',
        seller=seller,
        success=success,
        error=error
    )

# ─────────────────────────────
# EDIT SELLER
# ─────────────────────────────
@app.route('/edit_seller', methods=['POST'])
def edit_seller():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'Admin':
        return redirect(url_for('dashboard'))

    seller_id    = request.form['seller_id']
    full_name    = request.form['full_name']
    nin          = request.form['nin']
    phone        = request.form['phone']
    stall_number = request.form['stall_number']
    dues_amount  = request.form['dues_amount']

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE sellers
        SET full_name=?, nin=?, phone=?, stall_number=?, dues_amount=?
        WHERE seller_id=?
    """, (full_name, nin, phone, stall_number, dues_amount, seller_id))
    conn.commit()
    conn.close()
    return redirect(url_for('sellers'))


# ─────────────────────────────
# TOGGLE SELLER ACTIVE/INACTIVE
# ─────────────────────────────
@app.route('/toggle_seller/<int:seller_id>')
def toggle_seller(seller_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'Admin':
        return redirect(url_for('dashboard'))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE sellers
        SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END
        WHERE seller_id = ?
    """, (seller_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('sellers'))


# ─────────────────────────────
# MANAGE DUES RATES
# ─────────────────────────────
@app.route('/dues_rates', methods=['GET', 'POST'])
def dues_rates():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'Admin':
        return redirect(url_for('dashboard'))

    error = None
    success = None

    if request.method == 'POST':
        action = request.form['action']

        if action == 'add':
            category_name = request.form['category_name']
            daily_rate    = request.form['daily_rate']
            description   = request.form['description']
            try:
                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO dues_rates (category_name, daily_rate, description, created_by)
                    VALUES (?, ?, ?, ?)
                """, (category_name, daily_rate, description, session['user_id']))
                conn.commit()
                conn.close()
                success = f"Category '{category_name}' added successfully!"
            except Exception as e:
                error = f'Error: {str(e)}'

        elif action == 'edit':
            rate_id       = request.form['rate_id']
            category_name = request.form['category_name']
            daily_rate    = request.form['daily_rate']
            description   = request.form['description']
            try:
                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE dues_rates
                    SET category_name=?, daily_rate=?, description=?
                    WHERE rate_id=?
                """, (category_name, daily_rate, description, rate_id))
                conn.commit()
                conn.close()
                success = f"'{category_name}' updated successfully!"
            except Exception as e:
                error = f'Error: {str(e)}'

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM dues_rates ORDER BY category_name")
    all_rates = cursor.fetchall()
    conn.close()

    return render_template('dues_rates.html', rates=all_rates, success=success, error=error)


# ─────────────────────────────
# TOGGLE RATE ACTIVE/INACTIVE
# ─────────────────────────────
@app.route('/toggle_rate/<int:rate_id>')
def toggle_rate(rate_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'Admin':
        return redirect(url_for('dashboard'))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE dues_rates
        SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END
        WHERE rate_id = ?
    """, (rate_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('dues_rates'))


# ─────────────────────────────
# GET RATE BY CATEGORY (AJAX)
# ─────────────────────────────
@app.route('/get_rate/<int:rate_id>')
def get_rate(rate_id):
    from flask import jsonify
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT daily_rate FROM dues_rates WHERE rate_id=?", (rate_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return jsonify({'daily_rate': float(row.daily_rate)})
    return jsonify({'daily_rate': 0})


# ─────────────────────────────
# REPORTS
# ─────────────────────────────
@app.route('/reports')
def reports():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session['role'] != 'Admin':
        return redirect(url_for('dashboard'))

    from_date = request.args.get('from_date', '')
    to_date   = request.args.get('to_date', '')

    conn = get_connection()
    cursor = conn.cursor()

    # Today's total
    cursor.execute("""
        SELECT ISNULL(SUM(amount_paid), 0), COUNT(*)
        FROM payments
        WHERE payment_date = CAST(GETDATE() AS DATE)
    """)
    row = cursor.fetchone()
    today_total = row[0]
    today_count = row[1]

    # This month's total
    cursor.execute("""
        SELECT ISNULL(SUM(amount_paid), 0), COUNT(*)
        FROM payments
        WHERE MONTH(payment_date) = MONTH(GETDATE())
        AND YEAR(payment_date) = YEAR(GETDATE())
    """)
    row = cursor.fetchone()
    month_total = row[0]
    month_count = row[1]

    # Filtered payments with seller and receipt details
    if from_date and to_date:
        cursor.execute("""
            SELECT p.payment_id, p.payment_date, p.payment_time,
                   s.full_name AS seller_name, s.stall_number, s.market_zone,
                   p.amount_paid, p.payment_status,
                   u.full_name AS collected_by,
                   r.receipt_number
            FROM payments p
            JOIN sellers s ON p.seller_id = s.seller_id
            JOIN users u ON p.collected_by = u.user_id
            LEFT JOIN receipts r ON p.payment_id = r.payment_id
            WHERE p.payment_date BETWEEN ? AND ?
            ORDER BY p.payment_date DESC, p.payment_time DESC
        """, (from_date, to_date))
    else:
        cursor.execute("""
            SELECT p.payment_id, p.payment_date, p.payment_time,
                   s.full_name AS seller_name, s.stall_number, s.market_zone,
                   p.amount_paid, p.payment_status,
                   u.full_name AS collected_by,
                   r.receipt_number
            FROM payments p
            JOIN sellers s ON p.seller_id = s.seller_id
            JOIN users u ON p.collected_by = u.user_id
            LEFT JOIN receipts r ON p.payment_id = r.payment_id
            ORDER BY p.payment_date DESC, p.payment_time DESC
        """)

    payments = cursor.fetchall()
    conn.close()

    filtered_total = sum(p.amount_paid for p in payments)

    # Build chart data from payments
    chart_data = [
        {'date': str(p.payment_date), 'amount': float(p.amount_paid), 'market': p.market_zone or 'Unknown'}
        for p in payments
    ]

    return render_template('reports.html',
        payments=payments,
        today_total=today_total,
        today_count=today_count,
        month_total=month_total,
        month_count=month_count,
        filtered_total=filtered_total,
        from_date=from_date,
        to_date=to_date,
        chart_data=chart_data
    )


# ─────────────────────────────
# VIEW RECEIPTS
# ─────────────────────────────
@app.route('/receipts')
def receipts():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_connection()
    cursor = conn.cursor()

    # Admin sees all receipts; Tax Collector sees only their own
    if session['role'] == 'Admin':
        cursor.execute("""
            SELECT r.receipt_number, r.issued_at,
                   s.full_name AS seller_name, s.stall_number, s.market_zone,
                   r.amount, p.payment_date, p.payment_status,
                   u.full_name AS issued_by
            FROM receipts r
            JOIN payments p ON r.payment_id = p.payment_id
            JOIN sellers  s ON r.seller_id  = s.seller_id
            JOIN users    u ON r.issued_by   = u.user_id
            ORDER BY r.issued_at DESC
        """)
    else:
        cursor.execute("""
            SELECT r.receipt_number, r.issued_at,
                   s.full_name AS seller_name, s.stall_number, s.market_zone,
                   r.amount, p.payment_date, p.payment_status,
                   u.full_name AS issued_by
            FROM receipts r
            JOIN payments p ON r.payment_id = p.payment_id
            JOIN sellers  s ON r.seller_id  = s.seller_id
            JOIN users    u ON r.issued_by   = u.user_id
            WHERE r.issued_by = ?
            ORDER BY r.issued_at DESC
        """, (session['user_id'],))

    all_receipts = cursor.fetchall()
    conn.close()

    return render_template('receipts.html', receipts=all_receipts)


if __name__ == '__main__':
    app.run(debug=True)