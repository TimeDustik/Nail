import os, re
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from datetime import datetime, timedelta

app = Flask(__name__)
app.config['SECRET_KEY'] = 'qazwsxedc123!_nail_validation_v5'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///salon.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


class User(UserMixin):
    def __init__(self, id): self.id = id


class Config(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    day_name = db.Column(db.String(20), unique=True)
    start_time = db.Column(db.String(5), default="09:00")
    end_time = db.Column(db.String(5), default="20:00")
    is_workday = db.Column(db.Boolean, default=True)


class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    duration = db.Column(db.Integer, default=60)


class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    date = db.Column(db.String(10), nullable=False)
    time = db.Column(db.String(5), nullable=False)
    end_time = db.Column(db.String(5), nullable=False)
    services_names = db.Column(db.Text, nullable=False)
    total_price = db.Column(db.Integer, nullable=False)


@login_manager.user_loader
def load_user(user_id): return User("1") if user_id == "1" else None


with app.app_context():
    db.create_all()
    if not Config.query.first():
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        for d in days: db.session.add(Config(day_name=d))
        db.session.commit()


def get_free_slots(date_str, duration_mins):
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    day_name = date_obj.strftime('%A')
    config = Config.query.filter_by(day_name=day_name).first()
    if not config or not config.is_workday: return []
    start_day = datetime.strptime(config.start_time, "%H:%M")
    end_day = datetime.strptime(config.end_time, "%H:%M")
    booked = Appointment.query.filter_by(date=date_str).all()
    slots, curr, dur_td = [], start_day, timedelta(minutes=int(duration_mins))
    while curr + dur_td <= end_day:
        t_start, t_end = curr.strftime("%H:%M"), (curr + dur_td).strftime("%H:%M")
        if not any(t_start < b.end_time and t_end > b.time for b in booked):
            slots.append(t_start)
            curr += timedelta(minutes=15)
        else:
            curr += timedelta(minutes=5)
    return slots


@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        service_ids = request.form.getlist('services')
        date, time = request.form.get('date'), request.form.get('time')
        name, phone = request.form.get('name').strip(), request.form.get('phone').strip()

        # СЕРВЕРНА ВАЛІДАЦІЯ
        if not re.match(r"^[A-Za-zА-Яа-яЁёІіЇїЄє' ]+$", name):
            flash("Ім'я може містити лише літери!", "danger")
            return redirect(url_for('index'))
        if not re.match(r"^\+?[0-9]+$", phone):
            flash("Телефон може містити лише цифри та знак +!", "danger")
            return redirect(url_for('index'))

        services = Service.query.filter(Service.id.in_(service_ids)).all()
        if services and date and time:
            total_dur = sum(s.duration for s in services)
            total_price = sum(s.price for s in services)
            names = ", ".join([s.name for s in services])
            end_t = (datetime.strptime(time, "%H:%M") + timedelta(minutes=total_dur)).strftime("%H:%M")
            db.session.add(
                Appointment(customer_name=name, phone=phone, date=date, time=time, end_time=end_t, services_names=names,
                            total_price=total_price))
            db.session.commit()
            flash('Ви успішно записані!', 'success')
            return redirect(url_for('index'))
    return render_template('index.html', services=Service.query.all())


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if request.form.get('username') == 'admin' and request.form.get('password') == 'qazwsxedc123!':
            login_user(User("1"));
            return redirect(url_for('admin'))
        flash('Невірні дані', 'danger')
    return render_template('login.html')


@app.route('/logout')
def logout(): logout_user(); return redirect(url_for('index'))


@app.route('/admin', methods=['GET', 'POST'])
@login_required
def admin():
    if request.method == 'POST':
        db.session.add(Service(name=request.form.get('name'), price=int(request.form.get('price')),
                               duration=int(request.form.get('duration'))))
        db.session.commit();
        return redirect(url_for('admin'))
    return render_template('admin.html',
                           appointments=Appointment.query.order_by(Appointment.date, Appointment.time).all(),
                           services=Service.query.all(), config_list=Config.query.all())


@app.route('/admin/update_schedule', methods=['POST'])
@login_required
def update_schedule():
    for day in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']:
        conf = Config.query.filter_by(day_name=day).first()
        conf.start_time, conf.end_time = request.form.get(f'start_{day}'), request.form.get(f'end_{day}')
        conf.is_workday = True if request.form.get(f'work_{day}') else False
    db.session.commit();
    flash('Графік оновлено!', 'success');
    return redirect(url_for('admin'))


@app.route('/admin/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_service(id):
    s = Service.query.get_or_404(id)
    if request.method == 'POST':
        s.name, s.price, s.duration = request.form.get('name'), int(request.form.get('price')), int(
            request.form.get('duration'))
        db.session.commit();
        return redirect(url_for('admin'))
    return render_template('edit_service.html', service=s)


@app.route('/admin/del_booking/<int:id>')
@login_required
def delete_booking(id):
    b = Appointment.query.get(id);
    db.session.delete(b);
    db.session.commit();
    return redirect(url_for('admin'))


@app.route('/admin/del_service/<int:id>')
@login_required
def delete_service(id):
    s = Service.query.get(id);
    db.session.delete(s);
    db.session.commit();
    return redirect(url_for('admin'))


@app.route('/get_slots/<date>/<int:duration>')
def slots(date, duration): return jsonify(get_free_slots(date, duration))


if __name__ == '__main__':
    # Render передає порт через змінну оточення PORT
    port = int(os.environ.get("PORT", 5000))
    # Хост обов'язково має бути 0.0.0.0 для деплою
    app.run(host='0.0.0.0', port=port)