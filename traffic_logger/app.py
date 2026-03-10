from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import qrcode
import io
import base64
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'traffic_secret_key_2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///violations.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ─── Model ────────────────────────────────────────────────────────────────────

class Violation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    vehicle_number = db.Column(db.String(20), nullable=False)
    violation_type = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    date = db.Column(db.String(20), nullable=False)
    fine_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(10), default='Unpaid')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Violation {self.vehicle_number}>'

# ─── Routes ───────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    total = Violation.query.count()
    unpaid = Violation.query.filter_by(status='Unpaid').count()
    paid = Violation.query.filter_by(status='Paid').count()
    recent = Violation.query.order_by(Violation.created_at.desc()).limit(5).all()
    return render_template('index.html', total=total, unpaid=unpaid, paid=paid, recent=recent)

@app.route('/add', methods=['GET', 'POST'])
def add_violation():
    if request.method == 'POST':
        vehicle_number = request.form['vehicle_number'].upper().strip()
        violation_type = request.form['violation_type']
        location = request.form['location']
        date = request.form['date']
        fine_amount = float(request.form['fine_amount'])

        v = Violation(
            vehicle_number=vehicle_number,
            violation_type=violation_type,
            location=location,
            date=date,
            fine_amount=fine_amount
        )
        db.session.add(v)
        db.session.commit()
        flash(f'Violation logged for {vehicle_number}!', 'success')
        return redirect(url_for('challan', violation_id=v.id))

    violation_types = [
        'No Helmet', 'Overspeeding', 'Red Light Jump',
        'Wrong Side Driving', 'No Seatbelt', 'Drunk Driving',
        'No License', 'Illegal Parking', 'Mobile Phone Use', 'Other'
    ]
    return render_template('add_violation.html', violation_types=violation_types,
                           today=datetime.today().strftime('%Y-%m-%d'))

@app.route('/history')
def history():
    search = request.args.get('search', '').upper().strip()
    status_filter = request.args.get('status', '')
    type_filter = request.args.get('type', '')
    date_filter = request.args.get('date', '')

    query = Violation.query

    if search:
        query = query.filter(Violation.vehicle_number.like(f'%{search}%'))
    if status_filter:
        query = query.filter_by(status=status_filter)
    if type_filter:
        query = query.filter(Violation.violation_type == type_filter)
    if date_filter:
        query = query.filter(Violation.date == date_filter)

    violations = query.order_by(Violation.created_at.desc()).all()

    violation_types = db.session.query(Violation.violation_type).distinct().all()
    violation_types = [v[0] for v in violation_types]

    return render_template('history.html', violations=violations,
                           search=search, status_filter=status_filter,
                           type_filter=type_filter, date_filter=date_filter,
                           violation_types=violation_types)

@app.route('/update_status/<int:violation_id>', methods=['POST'])
def update_status(violation_id):
    v = Violation.query.get_or_404(violation_id)
    v.status = 'Paid' if v.status == 'Unpaid' else 'Unpaid'
    db.session.commit()
    flash(f'Status updated to {v.status}!', 'success')
    next_page = request.form.get('next', 'history')
    if next_page == 'challan':
        return redirect(url_for('challan', violation_id=violation_id))
    return redirect(url_for('history'))

@app.route('/challan/<int:violation_id>')
def challan(violation_id):
    v = Violation.query.get_or_404(violation_id)
    # Generate QR code pointing to public status page
    public_url = url_for('status', violation_id=v.id, _external=True)
    qr = qrcode.QRCode(version=1, box_size=6, border=4)
    qr.add_data(public_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    qr_b64 = base64.b64encode(buf.getvalue()).decode('utf-8')
    return render_template('challan.html', violation=v, qr_code=qr_b64)

@app.route('/status/<int:violation_id>')
def status(violation_id):
    v = Violation.query.get_or_404(violation_id)
    return render_template('status.html', violation=v)

@app.route('/delete/<int:violation_id>', methods=['POST'])
def delete_violation(violation_id):
    v = Violation.query.get_or_404(violation_id)
    db.session.delete(v)
    db.session.commit()
    flash('Violation record deleted.', 'info')
    return redirect(url_for('history'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
