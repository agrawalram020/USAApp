

from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, or_, text
from datetime import datetime, timedelta, timezone, date
from functools import wraps
import uuid
import os

app = Flask(__name__)
app.secret_key = 'unity_arena_ultra_v18_premium'

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://neondb_owner:npg_lXSIMtk05eHv@ep-bold-wave-adctsiey-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require")
BLDN_Schema = "bldn2"
USAM_Schema = 'testunity2'
MAIN_ACCOUNTS = ["AXS", "KM", "Playo", "Cash"]
INTERMEDIATE_ACCOUNTS = ["ARN", "GLS"]
PARTNERS = ["Amrendra", "Sandeep", "Ranveer", "Ram"]


# --- India Timezone Helper ---
def get_india_time():
    # Fixed offset for India Standard Time (UTC+5:30)
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).replace(tzinfo=None)
    
def parse_date_only(s):
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except:
        return None


def parse_datetime_from_date(s):
    d = parse_date_only(s)
    if not d:
        return None
    return datetime(d.year, d.month, d.day, 0, 0, 0)
    
def seed_if_empty():
    if Account.query.count() == 0:
        for a in MAIN_ACCOUNTS:
            db.session.add(Account(name=a, type="main", balance=0))
        for a in INTERMEDIATE_ACCOUNTS:
            db.session.add(Account(name=a, type="intermediate", balance=0))
        for p in PARTNERS:
            db.session.add(Account(name=p, type="partner", balance=0))
        db.session.commit()
        
def recompute_balances():
    accounts = Account.query.all()

    # only CURRENT transactions should count in balances
    current_tx = Transaction.query.filter_by(is_current=True)

    for acc in accounts:
        incoming = current_tx.with_entities(func.sum(Transaction.amount)).filter(
            Transaction.to_account == acc.name
        ).scalar()

        outgoing = current_tx.with_entities(func.sum(Transaction.amount)).filter(
            Transaction.from_account == acc.name
        ).scalar()

        incoming = float(incoming or 0)
        outgoing = float(outgoing or 0)
        acc.balance = round(incoming - outgoing, 2)

    db.session.commit()

# --- Database Connection ---
DB_URL = 'postgresql://neondb_owner:npg_lXSIMtk05eHv@ep-bold-wave-adctsiey-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require'
app.config['SQLALCHEMY_DATABASE_URI'] = DB_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- Models ---
class Account(db.Model):
    __tablename__ = "accounts"
    __table_args__ = {"schema": BLDN_Schema}

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), unique=True, nullable=False)
    type = db.Column(db.String(20), nullable=False)
    balance = db.Column(db.Numeric(18, 2), default=0)


class Transaction(db.Model):
    __tablename__ = "transactions"
    __table_args__ = {"schema": BLDN_Schema}

    id = db.Column(db.Integer, primary_key=True)

    # SCD Type 2 fields
    business_key = db.Column(db.Integer, nullable=False)  # stable key
    version = db.Column(db.Integer, default=1)
    is_current = db.Column(db.Boolean, default=True)
    valid_from = db.Column(db.DateTime, default=datetime.utcnow)
    valid_to = db.Column(db.DateTime, nullable=True)

    from_account = db.Column(db.String(60), nullable=False)
    to_account = db.Column(db.String(60), nullable=False)
    amount = db.Column(db.Numeric(18, 2), nullable=False)
    category = db.Column(db.String(20), default="transfer")  # income/expense/transfer
    note = db.Column(db.String(255), default="")
    poskey = db.Column(db.String(255), default="")
    filtertype = db.Column(db.String(255), default="")
    created_by = db.Column(db.String(60), nullable=False, default="SYSTEM")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Product(db.Model):
    __table_args__ = {'schema': USAM_Schema}
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    category = db.Column(db.String(50)) 
    buy_price = db.Column(db.Integer, default=0)
    sell_price = db.Column(db.Integer, nullable=False)
    stock = db.Column(db.Integer, default=0)
    low_stock_limit = db.Column(db.Integer, default=5)

class USATransaction(db.Model):
    __table_args__ = {'schema': USAM_Schema}
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.String(50))
    item_name = db.Column(db.String(100))
    category = db.Column(db.String(50)) 
    qty = db.Column(db.Integer)
    total_sell = db.Column(db.Integer)
    total_cost = db.Column(db.Integer)
    court = db.Column(db.Integer, default=1)
    mobile = db.Column(db.String(20))
    description = db.Column(db.Text) 
    created_by = db.Column(db.String(50))
    status = db.Column(db.String(20), default='Completed')
    timestamp = db.Column(db.DateTime, default=get_india_time) # Uses India Time
    
class MonthlyPass(db.Model):
    __table_args__ = {'schema': USAM_Schema}
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    mobile = db.Column(db.String(20))
    court = db.Column(db.Integer) # Added field
    slot = db.Column(db.String(50)) # Added field
    amount = db.Column(db.Integer)
    payment_type = db.Column(db.String(50))
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    description = db.Column(db.Text)
    created_by = db.Column(db.String(50))
    timestamp = db.Column(db.DateTime, default=get_india_time)

class Expense(db.Model):
    __table_args__ = {'schema': USAM_Schema}
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100))
    amount = db.Column(db.Integer)
    category = db.Column(db.String(50)) 
    created_by = db.Column(db.String(50))
    timestamp = db.Column(db.DateTime, default=get_india_time) # Uses India Time

class ExternalProfit(db.Model):
    __table_args__ = {'schema': USAM_Schema}
    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(50)) 
    amount = db.Column(db.Integer)
    description = db.Column(db.Text)
    created_by = db.Column(db.String(50))
    timestamp = db.Column(db.DateTime, default=get_india_time) # Uses India Time

class Task(db.Model):
    __table_args__ = {'schema': USAM_Schema}
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    assigned_to = db.Column(db.String(50))
    priority = db.Column(db.String(20))
    status = db.Column(db.String(20), default='Pending')
    deadline = db.Column(db.Date) # New Field: Deadline
    comments = db.Column(db.Text, default="") # New Field: Comments storage
    created_by = db.Column(db.String(50))
    timestamp = db.Column(db.DateTime, default=get_india_time)
    
class StaffLedger(db.Model):
    __table_args__ = {'schema': USAM_Schema}
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(20)) # 'Income' or 'Expense'
    account = db.Column(db.String(50)) # 'Arun Account', 'Gulesh Account', 'Cash'
    amount = db.Column(db.Integer)
    purpose = db.Column(db.String(100))
    description = db.Column(db.Text)
    created_by = db.Column(db.String(50))
    timestamp = db.Column(db.DateTime, default=get_india_time)

with app.app_context():
    db.session.execute(text("CREATE SCHEMA IF NOT EXISTS {};".format(USAM_Schema)))
    db.create_all()
    seed_if_empty()
    recompute_balances()


# --- Auth ---
USERS = {'ram': 'unity77', 'ranvir': 'unity77', 'amrendra': 'unity77', 'sandeep': 'unity77', 'arun': 'manager123', 'gulesh': 'manager123'}
OWNERS = ['ram', 'ranvir', 'amrendra', 'sandeep']
MANAGERS = ['Arun', 'Gulesh']

def get_next_business_key():
    mx = db.session.query(func.max(Transaction.business_key)).scalar()
    return int(mx or 0) + 1

def login_required(role_needed=None):
    def wrapper(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if 'user' not in session: return redirect(url_for('login'))
            if role_needed == 'owner' and session.get('role') != 'owner': return "Unauthorized", 403
            return f(*args, **kwargs)
        return decorated
    return wrapper

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        u, p = request.form.get('user').lower(), request.form.get('pass')
        if u in USERS and USERS[u] == p:
            session['user'] = u.capitalize()
            session['role'] = 'owner' if u in OWNERS else 'manager'
            return redirect(url_for('index'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/')
@login_required()
def index():
    now_ist = get_india_time()
    prods = Product.query.order_by(Product.name).all()
    # Query filtered by India current date
    today_txns = USATransaction.query.filter(db.func.date(USATransaction.timestamp) == now_ist.date()).order_by(USATransaction.timestamp.desc()).all()
    today_total = sum(t.total_sell for t in today_txns if t.status == 'Completed')
    today_txns = USATransaction.query.filter(db.func.date(USATransaction.timestamp) >= now_ist.date()-timedelta(days=1)).order_by(USATransaction.timestamp.desc()).all()
    slots = ["6 to 7 AM", "7 to 8AM", "8 to 9 AM", "9 to 10 AM", "10 to 11 AM", "11 to 12 AM", "12 to 1 PM", "1 to 2 PM", "2 to 3 PM", "3 to 4 PM", "4 to 5 PM", "5 to 6 PM", "6 to 7 PM", "7 to 8 PM", "8 to 9 PM", "9 to 10 PM", "10 to 11 PM", "11 to 12 PM", "12 to 1 AM", "1 to 2 AM"]
    return render_template('index.html', products=prods, slots=slots, today_txns=today_txns, today_total=today_total)

# --- Monthly Pass Routes ---
@app.route('/passes')
@login_required()
def passes():
    all_passes = MonthlyPass.query.order_by(MonthlyPass.timestamp.desc()).all()
    today = get_india_time().date()
    default_end = (today + timedelta(days=30)).strftime('%Y-%m-%d')
    # Define slots here to pass to the template
    slots = ["6 to 7 AM", "7 to 8AM", "8 to 9 AM", "9 to 10 AM", "10 to 11 AM", "11 to 12 AM", "12 to 1 PM", "1 to 2 PM", "2 to 3 PM", "3 to 4 PM", "4 to 5 PM", "5 to 6 PM", "6 to 7 PM", "7 to 8 PM", "8 to 9 PM", "9 to 10 PM", "10 to 11 PM", "11 to 12 PM", "12 to 1 AM", "1 to 2 AM"]
    return render_template('passes.html', passes=all_passes, today=today, default_end=default_end, slots=slots)

@app.route('/pass/check_conflict', methods=['POST'])
@login_required()
def check_conflict():
    data = request.json
    court = int(data.get('court'))
    slot = data.get('slot')
    start = datetime.strptime(data.get('start_date'), '%Y-%m-%d').date()
    
    # Check for overlapping active passes
    conflict = MonthlyPass.query.filter(
        MonthlyPass.court == court,
        MonthlyPass.slot == slot,
        MonthlyPass.end_date >= start
    ).first()
    
    if conflict:
        return jsonify({
            "conflict": True, 
            "message": f"Conflict! Court {court} at {slot} is already taken by {conflict.name} until {conflict.end_date.strftime('%d %b')}."
        })
    return jsonify({"conflict": False})

@app.route('/pass/add', methods=['POST'])
@login_required()
def add_pass():
    pay_mode = request.form['payment_type']
    name = request.form['name']
    amount = int(request.form['amount'])
    mobile=request.form['mobile']
    court=int(request.form['court'])
    slot=request.form['slot']
    start_date=datetime.strptime(request.form['start_date'], '%Y-%m-%d').date()
    end_date=datetime.strptime(request.form['end_date'], '%Y-%m-%d').date(),
    description=request.form.get('desc', ''),
    new_pass = MonthlyPass(
        name=name,
        mobile=mobile,
        court=court,
        slot=slot,
        amount=amount,
        payment_type=pay_mode,
        start_date=start_date,
        end_date=end_date,
        description=description,
        created_by=session['user']
    )
    db.session.add(new_pass)

    # 1. Standard Ledger Entry (For Daily Revenue)
    txn = USATransaction(
        order_id=str(uuid.uuid4())[:8],
        item_name=f"Pass: {name}",
        category='Booking',
        qty=1,
        total_sell=amount,
        total_cost=0,
        court=new_pass.court,
        mobile=new_pass.mobile,
        description=f"Monthly Pass ({pay_mode})",
        created_by=session['user'],
        status='Completed'
    )
    db.session.add(txn)
    # 2. Automatic StaffLedger Entry for Offline/Staff Payments
    offline_modes = ['Cash', 'Arun Account', 'Gulesh Account']
    if pay_mode in offline_modes:
        staff_log = StaffLedger(
            type='Income',
            account=pay_mode,
            amount=amount,
            purpose=f"Monthly Pass: {name}",
            description="Auto-generated from Pass Page",
            created_by=session['user']
        )
        db.session.add(staff_log)
    db.session.commit()
    
    #3 . in bldn app --------------------------------------------------------------------------------------------------------
    if 'UPI (Direct)'== pay_mode:
        to_account = 'AXS'
    elif 'Arun Account'== pay_mode:
        to_account = 'ARN'
    elif 'Gulesh Account'== pay_mode:
        to_account = 'GLS'
    else:
        to_account = pay_mode
    note = 'USAM monthly pass - '+ str(pay_mode) + ' | ' + name + ' | ' + str(mobile) + ' | ' + str(court) + ' | ' + str(slot) + ' | ' + str(amount) + ' | ' + str(start_date) + ' | ' + str(end_date) 
    # note = 'USAM stock Purchase - ' + name + str(qty) + str(buy) + str(sell) + str(cat)
    tx_date = get_india_time()
    acc = Account.query.filter_by(name=to_account).first()
    dt = parse_datetime_from_date(tx_date) or datetime.utcnow()
    business_key = get_next_business_key()
    db.session.add(Transaction(
        business_key=business_key,
        version=1,
        is_current=True,
        valid_from=datetime.utcnow(),
        from_account='SYSTEM',
        to_account=to_account,
        amount=amount,
        note=note,
        category="income",
        filtertype = "Monthly Pass",
        created_by=session.get("user"),
        created_at=dt
    ))
    print(business_key, note, dt, session.get("user"))
    db.session.commit()
    # --------------------------------------------------------------------------------------------------------
    
    recompute_balances()
    return redirect(url_for('passes'))

@app.route('/pass/delete/<int:id>', methods=['POST'])
@login_required('owner')
def delete_pass(id):
    # p = MonthlyPass.query.get(id)
    # if p:
        # db.session.delete(p)
        # db.session.commit()
    return redirect(url_for('passes'))

@app.route('/staff_ledger')
@login_required()
def staff_ledger():
    logs = StaffLedger.query.order_by(StaffLedger.timestamp.desc()).all()
    
    # Calculate current balances held by staff/cash
    balances = {"Arun Account": 0, "Gulesh Account": 0, "Cash": 0}
    for log in logs:
        if log.type == 'Income':
            balances[log.account] = balances.get(log.account, 0) + log.amount
        else:
            balances[log.account] = balances.get(log.account, 0) - log.amount
    recompute_balances()        
    return render_template('staff_ledger.html', logs=logs, balances=balances)

@app.route('/staff_ledger/add', methods=['POST'])
@login_required()
def add_staff_log():
    log_type = request.form.get('type')
    amount = int(request.form.get('amount'))
    acc = request.form.get('account')
    purp = request.form.get('purpose')
    new_log = StaffLedger(
        type=log_type,
        account=acc,
        amount=amount,
        purpose=purp,
        description=request.form.get('desc'),
        created_by=session['user']
    )
    db.session.add(new_log)
    
    # Mirroring to Dashboard Analytics
    if log_type == 'Income':
        # Counted as External Revenue
        db.session.add(ExternalProfit(
            source=f"Staff Col: {acc}",
            amount=amount,
            description=f"{purp}",
            created_by=session['user']
        ))
    else:
        # Counted as Business Expense
        db.session.add(Expense(
            title=f"Staff Paid: {purp} ({acc})",
            amount=amount,
            category='Misc',
            created_by=session['user']
        ))
    db.session.commit()
    # ----------------------------------------------------------------------------------------------
    from_account = to_account = 'SYSTEM'
    temp = ''
    if 'Arun Account'== acc:
        temp = 'ARN'
    elif 'Gulesh Account'== acc:
        temp = 'GLS'
    else:
        temp = acc
    if log_type == 'Income':
        to_account = temp
        from_account = 'SYSTEM'
    else:
        to_account = 'SYSTEM'
        from_account = temp
    note = 'USAM staff lender - ' + str(purp)
    # note = 'USAM stock Purchase - ' + name + str(qty) + str(buy) + str(sell) + str(cat)
    tx_date = get_india_time()
    dt = parse_datetime_from_date(tx_date) or datetime.utcnow()
    business_key = get_next_business_key()
    db.session.add(Transaction(
        business_key=business_key,
        version=1,
        is_current=True,
        valid_from=datetime.utcnow(),
        from_account=from_account,
        to_account=to_account,
        amount=amount,
        note=note,
        filtertype = acc + ' ' + log_type,
        category=log_type.lower(),
        created_by=session.get("user"),
        created_at=dt
    ))
    print(business_key, note, dt, session.get("user"))
    db.session.commit()
    recompute_balances()
    # ----------------------------------------------------------------------------------------------
    return redirect(url_for('staff_ledger'))

@app.route('/tasks')
@login_required()
def tasks():
    now_ist = get_india_time().date()
    if session['role'] == 'owner':
        all_tasks = Task.query.order_by(Task.timestamp.desc()).all()
    else:
        all_tasks = Task.query.filter_by(assigned_to=session['user']).order_by(Task.timestamp.desc()).all()
    
    # Calculate days remaining for display
    for t in all_tasks:
        if t.deadline:
            diff = (t.deadline - now_ist).days
            t.days_left = diff
        else:
            t.days_left = None
            
    return render_template('tasks.html', tasks=all_tasks, managers=MANAGERS, today=now_ist)

@app.route('/task/add', methods=['POST'])
@login_required('owner')
def add_task():
    deadline_val = request.form.get('deadline')
    deadline = datetime.strptime(deadline_val, '%Y-%m-%d').date() if deadline_val else None
    t = Task(
        title=request.form['title'],
        description=request.form['desc'],
        assigned_to=request.form['assignee'],
        priority=request.form['priority'],
        deadline=deadline,
        created_by=session['user']
    )
    db.session.add(t)
    db.session.commit()
    return redirect(url_for('tasks'))

@app.route('/task/comment/<int:id>', methods=['POST'])
@login_required()
def add_comment(id):
    t = Task.query.get(id)
    comment = request.form.get('comment')
    if t and comment:
        timestamp = get_india_time().strftime('%d %b, %H:%M')
        new_entry = f"[{timestamp}] {session['user']}: {comment}\n"
        t.comments = (t.comments or "") + new_entry
        db.session.commit()
    return redirect(url_for('tasks'))

@app.route('/task/complete/<int:id>', methods=['POST'])
@login_required()
def complete_task(id):
    t = Task.query.get(id)
    if t:
        t.status = 'Completed'
        db.session.commit()
    return redirect(url_for('tasks'))

@app.route('/task/delete/<int:id>', methods=['POST'])
@login_required('owner')
def delete_task(id):
    t = Task.query.get(id)
    if t:
        db.session.delete(t)
        db.session.commit()
    return redirect(url_for('tasks'))

@app.route('/submit_order', methods=['POST'])
@login_required()
def submit_order():
    data = request.json
    print(data)
    order_id = str(uuid.uuid4())[:8]
    status = data.get('status', 'Completed')
    for item in data['items']:
        p = Product.query.filter_by(name=item['name']).first()
        cost = int(p.buy_price * item['qty']) if (p and p.category == 'Sale') else 0
        if p and p.category == 'Sale': p.stock -= item['qty']
        txn = USATransaction(order_id=order_id, item_name=item['name'], category=item['category'], qty=item['qty'], total_sell=int(item['price'] * item['qty']), total_cost=cost, court=int(item.get('court', 1)), mobile=item.get('mobile', ''), description=item.get('desc', ''), created_by=session['user'], status=status, timestamp=get_india_time())
        db.session.add(txn)
    db.session.commit()
    # {'items': [{'name': 'sheos ', 'price': 50, 'category': 'Rent', 'qty': 2}, {'name': 'mavis 350', 'price': 250, 'category': 'Sale', 'qty': 1}, {'name': 'ttttt', 'price': 50, 'category': 'Sale', 'qty': 3}, {'name': 'B: rahul', 'price': 379, 'category': 'Booking', 'qty': 1, 'court': '2', 'mobile': '78784745', 'desc': 'dfdfs'}], 'status': 'Pending'}
    # ------------------------------------------------------------------------------------------------------------
    business_key = get_next_business_key()
    tx_date = get_india_time()
    dt = parse_datetime_from_date(tx_date) or datetime.utcnow()
    for item in data['items']:
        poskey = str(order_id) + str(item['name'])
        filtertype = item['name'].split(':')[0] + ' ' + item['category']
        db.session.add(Transaction(
            business_key=business_key,
            poskey = poskey,
            filtertype = filtertype,
            version=1,
            is_current=True,
            valid_from=datetime.utcnow(),
            from_account="SYSTEM",
            to_account="AXS",
            amount=int(item['price'] * item['qty']),
            note=item['name'],
            category="income",
            created_by=session.get("user"),
            created_at=dt
            ))
        db.session.commit()
    recompute_balances()
    # ------------------------------------------------------------------------------------------------------------
    return jsonify({"success": True})

@app.route('/complete_txn/<int:id>', methods=['POST'])
@login_required()
def complete_txn(id):
    t = USATransaction.query.get(id)
    if t:
        t.status = 'Completed'
        t.timestamp = get_india_time()
        db.session.commit()
    recompute_balances()
    return redirect(url_for('index'))

@app.route('/undo_txn/<int:id>', methods=['POST'])
@login_required()
def undo_txn(id):
    t = USATransaction.query.get(id)
    poskey = t.order_id+t.item_name
    if t and t.category == 'Sale':
        p = Product.query.filter_by(name=t.item_name).first()
        if p: p.stock += t.qty
    db.session.delete(t)
    db.session.commit()
    # -------------------------------------------------------------------------------------------------------------------
    # t = Transactions.query.get(poskey=poskey)
    p = Transaction.query.filter_by(poskey=poskey).first()
    t = Transaction.query.get(p.id)
    db.session.delete(t)
    db.session.commit()
    recompute_balances()
    # -------------------------------------------------------------------------------------------------------------------
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required('owner')
def dashboard():
    now_ist = get_india_time()
    list_to_check = ['Sale','Rent','Booking']
    start = request.args.get('start', (now_ist - timedelta(days=7)).strftime('%Y-%m-%d'))
    end = request.args.get('end', now_ist.strftime('%Y-%m-%d'))
    cat_filter = request.args.getlist('cat')
    t_q = USATransaction.query.filter(db.func.date(USATransaction.timestamp).between(start, end))
    e_q = Expense.query.filter(db.func.date(Expense.timestamp).between(start, end))
    ext_q = ExternalProfit.query.filter(db.func.date(ExternalProfit.timestamp).between(start, end))
    t_q = t_q.filter(db.false())
    e_q = ext_q.filter(db.false())
    ext_q = ext_q.filter(db.false())
    if cat_filter ==[]:
        cat_filter.append('All')

    if ('All' in cat_filter):
        t_q = USATransaction.query.filter(db.func.date(USATransaction.timestamp).between(start, end))
        e_q = Expense.query.filter(db.func.date(Expense.timestamp).between(start, end))
        ext_q = ExternalProfit.query.filter(db.func.date(ExternalProfit.timestamp).between(start, end))
        
    if any(value in list_to_check for value in cat_filter):
        t_q = USATransaction.query.filter(db.func.date(USATransaction.timestamp).between(start, end))
        e_q = Expense.query.filter(db.func.date(Expense.timestamp).between(start, end))
        t_q = t_q.filter(USATransaction.category.in_(cat_filter))
        e_q = e_q.filter(Expense.category .in_(cat_filter))
        
    if 'External' in cat_filter:
        ext_q = ExternalProfit.query.filter(db.func.date(ExternalProfit.timestamp).between(start, end))
        
    if 'Expense' in cat_filter:
        e_q = Expense.query.filter(db.func.date(Expense.timestamp).between(start, end))

    txns, exps, ext = t_q.all(), e_q.all(), ext_q.all()
    rev = sum(t.total_sell for t in txns if t.status == 'Completed') + sum(p.amount for p in ext)
    exp_total = sum(e.amount for e in exps)
    
    chart_data = {}
    for t in txns: 
        if t.status == 'Completed':
            chart_data[t.category] = chart_data.get(t.category, 0) + t.total_sell
    for p in ext: chart_data[p.source] = chart_data.get(p.source, 0) + p.amount
    for e in exps: chart_data[f"Exp: {e.category}"] = chart_data.get(f"Exp: {e.category}", 0) + e.amount

    return render_template('dashboard.html', revenue=rev, expenses_total=exp_total, profit=rev-exp_total, txns=txns, exps=exps, ext=ext, start=start, end=end, cat_filter=cat_filter, chart_data=chart_data)

@app.route('/inventory')
@login_required('owner')
def inventory():
    products = Product.query.order_by(Product.name).all()
    accounts = Account.query.order_by(Account.type, Account.name).all()
    return render_template('inventory.html', products=products, accounts=accounts)

@app.route('/product/add', methods=['POST'])
@login_required('owner')
def add_product():
    name, qty, buy, sell, cat, note = request.form['name'], int(request.form['stock']), int(request.form['buy']), int(request.form['sell']), request.form['cat'], request.form['note']
    account_name = request.form.get("account_name")
    print('aaaaa',account_name)
    db.session.add(Expense(title=f"Stock Purchase: {name} (x{qty})", amount=buy*qty, category=cat, created_by=session['user']))
    p = Product.query.filter_by(name=name).first()
    if p:
        p.stock += qty; p.buy_price, p.sell_price = buy, sell
    else:
        db.session.add(Product(name=name, category=cat, buy_price=buy, sell_price=sell, stock=qty))
    db.session.commit()
    # ------------------------------------------------------------------------------------------------------------
    from_account = request.form.get("account_name")
    amount = buy*qty
    note = 'USAM stock Purchase - '+ request.form.get("note", "")
    # note = 'USAM stock Purchase - ' + name + str(qty) + str(buy) + str(sell) + str(cat)
    tx_date = get_india_time()
    acc = Account.query.filter_by(name=from_account).first()
    dt = parse_datetime_from_date(tx_date) or datetime.utcnow()
    business_key = get_next_business_key()
    db.session.add(Transaction(
        business_key=business_key,
        version=1,
        is_current=True,
        valid_from=datetime.utcnow(),
        from_account=from_account,
        to_account="SYSTEM",
        amount=amount,
        note=note,
        category="expense",
        filtertype = name+' '+cat,
        created_by=session.get("user"),
        created_at=dt
    ))
    print(business_key, note, dt, session.get("user"))
    db.session.commit()
    recompute_balances()
    # ------------------------------------------------------------------------------------------------------------
    return redirect(url_for('inventory'))

# @app.route('/add_external', methods=['POST'])
# @login_required()
# def add_external():
    # date_val = request.form.get('date')
    # ts = datetime.strptime(date_val, '%Y-%m-%d') if date_val else get_india_time()
    # db.session.add(ExternalProfit(source=request.form['source'], amount=int(request.form['amount']), description=request.form['desc'], created_by=session['user'], timestamp=ts))
    # db.session.commit()
    # return redirect(url_for('dashboard'))

# @app.route('/add_expense', methods=['POST'])
# @login_required()
# def add_expense():
    # db.session.add(Expense(title=request.form['title'], amount=int(request.form['amount']), category=request.form['cat'], created_by=session['user'], timestamp=get_india_time()))
    # db.session.commit()
    # return redirect(url_for('dashboard'))
    
# -------------------------------------------------------------------------------------------------------------------


def parse_month_filter(month_str):
    """
    month_str format: YYYY-MM
    returns (start_datetime, end_datetime)
    """
    if not month_str:
        return None, None
    try:
        y, m = month_str.split("-")
        y = int(y)
        m = int(m)
        start = datetime(y, m, 1, 0, 0, 0)
        if m == 12:
            end = datetime(y + 1, 1, 1, 0, 0, 0)
        else:
            end = datetime(y, m + 1, 1, 0, 0, 0)
        return start, end
    except:
        return None, None


def apply_transaction_filters(query):
    """
    Applies filters on CURRENT transactions only.
    """
    query = query.filter(Transaction.is_current == True)

    q = request.args.get("q", "").strip()
    from_acc = request.args.get("from_account", "").strip()
    to_acc = request.args.get("to_account", "").strip()
    category = request.args.get("category", "").strip()
    min_amt = request.args.get("min_amount", "").strip()
    max_amt = request.args.get("max_amount", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()

    # Month selector
    month = request.args.get("month", "").strip()
    m_start, m_end = parse_month_filter(month)
    if m_start and m_end:
        query = query.filter(Transaction.created_at >= m_start, Transaction.created_at < m_end)

    if q:
        query = query.filter(or_(
            Transaction.from_account.ilike(f"%{q}%"),
            Transaction.to_account.ilike(f"%{q}%"),
            Transaction.note.ilike(f"%{q}%"),
            Transaction.created_by.ilike(f"%{q}%"),
        ))

    if from_acc:
        query = query.filter(Transaction.from_account == from_acc)

    if to_acc:
        query = query.filter(Transaction.to_account == to_acc)

    if category:
        query = query.filter(Transaction.category == category)

    if min_amt:
        try:
            query = query.filter(Transaction.amount >= float(min_amt))
        except:
            pass

    if max_amt:
        try:
            query = query.filter(Transaction.amount <= float(max_amt))
        except:
            pass

    df = parse_datetime_from_date(date_from)
    if df:
        query = query.filter(Transaction.created_at >= df)

    dt = parse_datetime_from_date(date_to)
    if dt:
        query = query.filter(Transaction.created_at <= dt.replace(hour=23, minute=59, second=59))

    return query


def get_filters_for_ui():
    return {
        "month": request.args.get("month", "").strip(),
        "q": request.args.get("q", "").strip(),
        "from_account": request.args.get("from_account", "").strip(),
        "to_account": request.args.get("to_account", "").strip(),
        "category": request.args.get("category", "").strip(),
        "min_amount": request.args.get("min_amount", "").strip(),
        "max_amount": request.args.get("max_amount", "").strip(),
        "date_from": request.args.get("date_from", "").strip(),
        "date_to": request.args.get("date_to", "").strip(),
        "limit": request.args.get("limit", "20").strip(),
        "page": request.args.get("page", "1").strip(),
    }


def build_querystring_without_page():
    args = dict(request.args)
    if "page" in args:
        args.pop("page")
    return args


def month_label(dt):
    return dt.strftime("%Y-%m")


def get_available_months():
    rows = (
        Transaction.query
        .filter(Transaction.is_current == True)
        .with_entities(func.date_trunc("month", Transaction.created_at).label("m"))
        .group_by("m")
        .order_by("m")
        .all()
    )
    months = []
    for r in rows:
        dt = r[0]
        months.append(dt.strftime("%Y-%m"))
    return months


def compute_monthwise_summary():
    # only CURRENT transactions
    all_tx = Transaction.query.filter_by(is_current=True).all()

    monthly = {}
    partner_monthly_taken = {p: {} for p in PARTNERS}

    for t in all_tx:
        m = month_label(t.created_at)
        if m not in monthly:
            monthly[m] = {"income": 0, "expense": 0, "profit": 0}

        amt = float(t.amount or 0)
        if t.category == "income":
            monthly[m]["income"] += amt
        elif t.category == "expense":
            monthly[m]["expense"] += amt

        if t.to_account in PARTNERS and t.category in ["transfer", "income"]:
            partner_monthly_taken[t.to_account][m] = partner_monthly_taken[t.to_account].get(m, 0) + amt

    for m in monthly:
        monthly[m]["profit"] = round(monthly[m]["income"] - monthly[m]["expense"], 2)
        monthly[m]["income"] = round(monthly[m]["income"], 2)
        monthly[m]["expense"] = round(monthly[m]["expense"], 2)

    months_sorted = sorted(monthly.keys())
    return {
        "months": months_sorted,
        "income": [monthly[m]["income"] for m in months_sorted],
        "expense": [monthly[m]["expense"] for m in months_sorted],
        "profit": [monthly[m]["profit"] for m in months_sorted],
        "partner_taken": partner_monthly_taken
    }



def scd2_update_transaction(old_tx, new_data):
    """
    SCD Type 2 logic:
    - old row is_current=False and valid_to set
    - new row inserted with same business_key, version+1, is_current=True
    """
    old_tx.is_current = False
    old_tx.valid_to = datetime.utcnow()

    new_tx = Transaction(
        business_key=old_tx.business_key,
        version=old_tx.version + 1,
        is_current=True,
        valid_from=datetime.utcnow(),

        from_account=new_data["from_account"],
        to_account=new_data["to_account"],
        amount=new_data["amount"],
        category=new_data["category"],
        note=new_data["note"],
        created_by=new_data["created_by"],
        created_at=new_data["created_at"],
    )

    db.session.add(new_tx)
    db.session.commit()
    recompute_balances()


@app.route("/financeindex", methods=["GET"])
@login_required('owner')
def financeindex():
    accounts = Account.query.order_by(Account.type, Account.name).all()

    # Month dropdown options
    available_months = get_available_months()
    selected_month = request.args.get("month", "").strip()

    # Pagination
    try:
        page = int(request.args.get("page", "1"))
    except:
        page = 1
    if page < 1:
        page = 1

    try:
        limit = int(request.args.get("limit", "20"))
    except:
        limit = 20
    if limit not in [10, 20, 50, 100]:
        limit = 20

    filtered_query = apply_transaction_filters(Transaction.query)

    total_count = filtered_query.count()
    total_pages = max(1, (total_count + limit - 1) // limit)
    if page > total_pages:
        page = total_pages

    transactions = (
        filtered_query
        .order_by(Transaction.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    # Partner withdrawn (overall)
    partner_taken = (
        db.session.query(Transaction.to_account, func.sum(Transaction.amount))
        .filter(Transaction.is_current == True)
        .filter(Transaction.to_account.in_(PARTNERS))
        .group_by(Transaction.to_account)
        .all()
    )
    partner_taken_map = {p: 0 for p in PARTNERS}
    for name, amt in partner_taken:
        partner_taken_map[name] = float(amt or 0)

    total_income = db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.is_current == True,
        Transaction.category == "income"
    ).scalar()
    total_income = float(total_income or 0)

    total_expense = db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.is_current == True,
        Transaction.category == "expense"
    ).scalar()
    total_expense = float(total_expense or 0)

    profit_total = round(total_income - total_expense, 2)
    profit_share = round(profit_total / 4, 2) if profit_total else 0

    partner_profit_map = {}
    for p in PARTNERS:
        partner_profit_map[p] = round(profit_share - partner_taken_map.get(p, 0), 2)

    month_summary = compute_monthwise_summary()

    # Sankey (filtered) LAST
    sankey_rows = (
        filtered_query.with_entities(Transaction.from_account, Transaction.to_account, func.sum(Transaction.amount))
        .group_by(Transaction.from_account, Transaction.to_account)
        .all()
    )
    sankey_data = []
    for f, t, amt in sankey_rows:
        sankey_data.append({"from": f, "to": t, "flow": float(amt or 0)})

    return render_template(
        "financeindex.html",
        accounts=accounts,
        transactions=transactions,
        partners=PARTNERS,
        partner_taken_map=partner_taken_map,
        partner_profit_map=partner_profit_map,
        profit_total=profit_total,
        profit_share=profit_share,
        filters=get_filters_for_ui(),
        total_count=total_count,
        page=page,
        total_pages=total_pages,
        limit=limit,
        query_args=build_querystring_without_page(),
        sankey_data=sankey_data,
        month_summary=month_summary,
        available_months=available_months,
        selected_month=selected_month,
        user=session.get("user"),
        today=date.today().strftime("%Y-%m-%d")
    )


@app.route("/add_balance", methods=["POST"])
@login_required()
def add_balance():
    account_name = request.form.get("account_name")
    amount = float(request.form.get("amount", 0))
    note = request.form.get("note", "")
    tx_date = request.form.get("tx_date")

    if amount <= 0:
        flash("Amount must be greater than 0", "danger")
        return redirect(url_for("financeindex"))

    dt = parse_datetime_from_date(tx_date) or datetime.utcnow()

    business_key = get_next_business_key()

    db.session.add(Transaction(
        business_key=business_key,
        version=1,
        is_current=True,
        valid_from=datetime.utcnow(),

        from_account="SYSTEM",
        to_account=account_name,
        amount=amount,
        note=note,
        category="income",
        created_by=session.get("user"),
        created_at=dt
    ))
    db.session.commit()
    recompute_balances()

    flash(f"Added Income ₹{amount} to {account_name}", "success")
    return redirect(url_for("financeindex"))


@app.route("/add_finance_expense", methods=["POST"])
@login_required()
def add_finance_expense():
    from_account = request.form.get("from_account")
    amount = float(request.form.get("amount", 0))
    note = request.form.get("note", "")
    tx_date = request.form.get("tx_date")

    if amount <= 0:
        flash("Expense amount must be > 0", "danger")
        return redirect(url_for("financeindex"))

    acc = Account.query.filter_by(name=from_account).first()
    if not acc:
        flash("Account not found", "danger")
        return redirect(url_for("financeindex"))

    if float(acc.balance or 0) < amount:
        flash(f"Insufficient balance in {from_account}", "danger")
        return redirect(url_for("financeindex"))

    dt = parse_datetime_from_date(tx_date) or datetime.utcnow()
    business_key = get_next_business_key()

    db.session.add(Transaction(
        business_key=business_key,
        version=1,
        is_current=True,
        valid_from=datetime.utcnow(),

        from_account=from_account,
        to_account="SYSTEM",
        amount=amount,
        note=note,
        category="expense",
        created_by=session.get("user"),
        created_at=dt
    ))
    db.session.commit()
    recompute_balances()

    flash(f"Expense ₹{amount} from {from_account}", "warning")
    return redirect(url_for("financeindex"))


@app.route("/transfer", methods=["POST"])
@login_required()
def transfer():
    from_account = request.form.get("from_account")
    to_account = request.form.get("to_account")
    amount = float(request.form.get("amount", 0))
    note = request.form.get("note", "")
    tx_date = request.form.get("tx_date")

    if from_account == to_account:
        flash("From and To account cannot be same", "danger")
        return redirect(url_for("financeindex"))

    if amount <= 0:
        flash("Amount must be greater than 0", "danger")
        return redirect(url_for("financeindex"))

    fa = Account.query.filter_by(name=from_account).first()
    if not fa:
        flash("Invalid FROM account", "danger")
        return redirect(url_for("financeindex"))

    if float(fa.balance or 0) < amount:
        flash(f"Insufficient balance in {from_account}", "danger")
        return redirect(url_for("financeindex"))

    dt = parse_datetime_from_date(tx_date) or datetime.utcnow()
    business_key = get_next_business_key()

    db.session.add(Transaction(
        business_key=business_key,
        version=1,
        is_current=True,
        valid_from=datetime.utcnow(),

        from_account=from_account,
        to_account=to_account,
        amount=amount,
        note=note,
        category="transfer",
        created_by=session.get("user"),
        created_at=dt
    ))
    db.session.commit()
    recompute_balances()

    flash(f"Transferred ₹{amount} from {from_account} → {to_account}", "success")
    return redirect(url_for("financeindex"))


@app.route("/transaction/edit/<int:tx_id>", methods=["GET", "POST"])
@login_required()
def edit_transaction(tx_id):
    tx = Transaction.query.get_or_404(tx_id)

    if request.method == "GET":
        accounts = Account.query.order_by(Account.type, Account.name).all()
        return render_template("edit_transaction.html", tx=tx, accounts=accounts)

    new_from = request.form.get("from_account")
    new_to = request.form.get("to_account")
    new_amount = float(request.form.get("amount", 0))
    new_note = request.form.get("note", "")
    new_category = request.form.get("category", "transfer")

    new_date = request.form.get("tx_date", "")
    dt = parse_datetime_from_date(new_date) or tx.created_at

    scd2_update_transaction(tx, {
        "from_account": new_from,
        "to_account": new_to,
        "amount": new_amount,
        "note": new_note,
        "category": new_category,
        "created_by": session.get("user"),
        "created_at": dt
    })

    flash("Transaction updated (SCD Type 2) ✅", "success")
    return redirect(url_for("financeindex"))


@app.route("/transaction/delete/<int:tx_id>", methods=["POST"])
@login_required()
def delete_transaction(tx_id):
    tx = Transaction.query.get_or_404(tx_id)

    # For delete, just mark current false (keep history)
    tx.is_current = False
    tx.valid_to = datetime.utcnow()
    db.session.commit()
    recompute_balances()

    flash("Transaction deleted (history kept) ✅", "success")
    return redirect(url_for("financeindex"))


@app.route("/export_excel", methods=["GET"])
@login_required()
def export_excel():
    query = apply_transaction_filters(Transaction.query)
    rows = query.order_by(Transaction.created_at.desc()).all()

    import pandas as pd

    data = []
    for t in rows:
        data.append({
            "Row ID": t.id,
            "Business Key": t.business_key,
            "Version": t.version,
            "Is Current": t.is_current,
            "Category": t.category,
            "From": t.from_account,
            "To": t.to_account,
            "Amount": float(t.amount),
            "Note": t.note,
            "Created By": t.created_by,
            "Created At": t.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            "Valid From": t.valid_from.strftime("%Y-%m-%d %H:%M:%S") if t.valid_from else "",
            "Valid To": t.valid_to.strftime("%Y-%m-%d %H:%M:%S") if t.valid_to else "",
        })

    df = pd.DataFrame(data)

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Transactions")

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="filtered_transactions.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# ---------------------------------------------------------------------------------------------------------------------

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
