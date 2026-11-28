"""
Aplikasi web untuk menampilkan hasil perbandingan Regresi Linear dan
Triple Exponential Smoothing (TES) pada data produksi pertanian.

Hasil model dibuat oleh notebook `Prediksi_Regresi_Linear_&_TES.ipynb`
dan disimpan di folder `outputs/`. Aplikasi ini hanya membaca hasil tersebut;
database MySQL dipakai untuk akun pengguna dan data mentah.
"""
import csv
import io
import json
import os
import re
import secrets
from datetime import datetime
from functools import wraps
from pathlib import Path

import pandas as pd
import pymysql
from flask import (Flask, Response, abort, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from pymysql.cursors import DictCursor
from werkzeug.security import check_password_hash, generate_password_hash

try:  # .env bersifat opsional
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / 'outputs'

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024  # batas upload 2 MB

DB_CONFIG = {
    'host': os.environ.get('DB_HOST', '127.0.0.1'),
    'port': int(os.environ.get('DB_PORT', 3306)),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', ''),
    'database': os.environ.get('DB_NAME', 'kopi-prediksi'),
}

USERNAME_RE = re.compile(r'^[A-Za-z0-9_]{3,50}$')
MIN_PASSWORD_LENGTH = 6
METRICS = ['MAE', 'MSE', 'RMSE', 'MAPE']


# ------------------------------------------------------------------ database
def get_db_connection():
    return pymysql.connect(charset='utf8mb4', cursorclass=DictCursor, **DB_CONFIG)


def test_db_connection():
    try:
        conn = get_db_connection()
        conn.close()
        return True
    except pymysql.MySQLError as e:
        app.logger.warning('Koneksi database gagal: %s', e)
        return False


# ---------------------------------------------------------------- keamanan
def csrf_token():
    if '_csrf' not in session:
        session['_csrf'] = secrets.token_urlsafe(32)
    return session['_csrf']


@app.before_request
def csrf_protect():
    if request.method != 'POST':
        return
    expected = session.get('_csrf')
    sent = request.form.get('_csrf') or request.headers.get('X-CSRF-Token')
    if not expected or not sent or not secrets.compare_digest(expected, sent):
        abort(400, description='Sesi formulir kedaluwarsa. Muat ulang halaman lalu coba lagi.')


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'username' not in session:
            flash('Silakan masuk terlebih dahulu.', 'info')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def password_matches(stored, given):
    """Cocokkan password; mendukung hash werkzeug dan data lama berupa teks biasa."""
    if stored.startswith(('scrypt:', 'pbkdf2:')):
        return check_password_hash(stored, given)
    return secrets.compare_digest(stored, given)


def hash_password(password):
    return generate_password_hash(password, method='pbkdf2:sha256')


# ------------------------------------------------------------ template utils
@app.template_filter('num')
def format_number(value, digits=2):
    try:
        return f'{float(value):,.{digits}f}'
    except (TypeError, ValueError):
        return '–'


app.jinja_env.globals['csrf_token'] = csrf_token


# ------------------------------------------------------------ hasil notebook
def read_json(rel_path):
    with open(OUTPUT_DIR / rel_path, encoding='utf-8') as f:
        return json.load(f)


def read_csv(rel_path):
    return pd.read_csv(OUTPUT_DIR / rel_path)


def load_results():
    """Ringkasan hasil notebook. Mengembalikan None jika notebook belum dijalankan."""
    try:
        summary = read_json('master_summary.json')
        evaluation = read_json('data/evaluation_metrics.json')
        lr_meta = read_json('models/linear_regression_metadata.json')
        tes_model = read_json('models/tes_model.json')
        split = read_json('data/split_info.json')
        conclusion = read_json('data/conclusion_summary.json')
    except (FileNotFoundError, json.JSONDecodeError, KeyError) as e:
        app.logger.warning('Hasil analisis belum tersedia: %s', e)
        return None

    lr = evaluation['linear_regression_metrics']
    tes = evaluation['tes_metrics']
    metric_rows = [
        {'name': m, 'lr': lr[m], 'tes': tes[m], 'winner': 'LR' if lr[m] < tes[m] else 'TES'}
        for m in METRICS
    ]
    data = summary['data_summary']
    return {
        'title': summary['project_info']['title'],
        'location': summary['project_info']['location'],
        'period': summary['project_info']['period'],
        'total_records': data['total_records'],
        'train_records': data['train_records'],
        'test_records': data['test_records'],
        'years': data['years_covered'],
        'split_ratio': data['train_test_split'],
        'split': split,
        'lr': lr,
        'tes': tes,
        'metric_rows': metric_rows,
        'best_method': evaluation['best_method'],
        'lr_meta': lr_meta,
        'tes_params': tes_model['optimal_params'],
        'season_length': tes_model.get('season_length', 12),
        'future': summary['future_predictions'],
        'recommendation': conclusion['recommendation'],
        'future_research': conclusion['future_research_suggestions'],
    }


def history_series():
    df = read_csv('data/processed_dataset.csv')
    return {
        'dates': df['Tanggal'].tolist(),
        'values': df['Hasil_Produksi'].round(2).tolist(),
    }


def test_comparison():
    df = read_csv('data/detailed_predictions_comparison.csv')
    return df.to_dict('records')


def future_predictions():
    df = read_csv('data/complete_future_predictions.csv')
    return df.to_dict('records')


def analysis_unavailable(template, **extra):
    flash('Hasil analisis belum ada. Jalankan notebook terlebih dahulu untuk membuat folder outputs/.', 'danger')
    return render_template(template, results=None, **extra)


def csv_response(rows, header, filename):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(header)
    writer.writerows(rows)
    return Response(output.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': f'attachment; filename={filename}'})


# ---------------------------------------------------------------- publik
@app.route('/')
def homepage():
    return render_template('index.html', results=load_results())


@app.route('/admin/login', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        try:
            conn = get_db_connection()
            with conn.cursor() as cur:
                cur.execute('SELECT * FROM users WHERE username = %s', (username,))
                user = cur.fetchone()
                valid = bool(user) and password_matches(user['password'], password)
                # Upgrade otomatis password lama (teks biasa) menjadi hash
                if valid and not user['password'].startswith(('scrypt:', 'pbkdf2:')):
                    cur.execute('UPDATE users SET password = %s WHERE id_user = %s',
                                (hash_password(password), user['id_user']))
                    conn.commit()
            conn.close()
        except pymysql.MySQLError as e:
            app.logger.error('Login gagal karena database: %s', e)
            flash('Tidak dapat terhubung ke database. Periksa konfigurasi DB_* di file .env.', 'danger')
            return render_template('admin/login.html')

        if valid:
            session.clear()
            session['username'] = user['username']
            session['nama_user'] = user['nama_user']
            return redirect(url_for('dashboard'))
        flash('Username atau password salah.', 'danger')

    return render_template('admin/login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Anda telah keluar.', 'info')
    return redirect(url_for('login'))


# ---------------------------------------------------------------- dashboard
@app.route('/dashboard')
@login_required
def dashboard():
    results = load_results()
    if results is None:
        return analysis_unavailable('dashboard/index.html')
    return render_template('dashboard/index.html', results=results, history=history_series())


# ---------------------------------------------------------------- pengguna
def validate_user_form(require_password):
    nama_user = request.form.get('nama_user', '').strip()
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    if len(nama_user) < 2:
        return None, 'Nama minimal 2 karakter.'
    if not USERNAME_RE.match(username):
        return None, 'Username 3–50 karakter dan hanya boleh huruf, angka, atau garis bawah.'
    if (require_password or password) and len(password) < MIN_PASSWORD_LENGTH:
        return None, f'Password minimal {MIN_PASSWORD_LENGTH} karakter.'
    return (nama_user, username, password), None


@app.route('/users')
@login_required
def users():
    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute('SELECT id_user, nama_user, username FROM users ORDER BY id_user')
        rows = cur.fetchall()
    conn.close()
    return render_template('users/index.html', users=rows)


@app.route('/users/add', methods=['POST'])
@login_required
def users_add():
    values, error = validate_user_form(require_password=True)
    if error:
        flash(error, 'danger')
        return redirect(url_for('users'))
    nama_user, username, password = values

    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute('SELECT 1 FROM users WHERE username = %s', (username,))
        if cur.fetchone():
            flash('Username sudah dipakai.', 'danger')
        else:
            cur.execute('INSERT INTO users (nama_user, username, password) VALUES (%s, %s, %s)',
                        (nama_user, username, hash_password(password)))
            conn.commit()
            flash(f'Pengguna {username} ditambahkan.', 'success')
    conn.close()
    return redirect(url_for('users'))


@app.route('/users/update', methods=['POST'])
@login_required
def users_update():
    user_id = request.form.get('id', type=int)
    values, error = validate_user_form(require_password=False)
    if error or user_id is None:
        flash(error or 'Data pengguna tidak valid.', 'danger')
        return redirect(url_for('users'))
    nama_user, username, password = values

    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute('SELECT username FROM users WHERE id_user = %s', (user_id,))
        current = cur.fetchone()
        cur.execute('SELECT 1 FROM users WHERE username = %s AND id_user != %s', (username, user_id))
        if current is None:
            flash('Pengguna tidak ditemukan.', 'danger')
        elif cur.fetchone():
            flash('Username sudah dipakai.', 'danger')
        else:
            if password:
                cur.execute('UPDATE users SET nama_user = %s, username = %s, password = %s WHERE id_user = %s',
                            (nama_user, username, hash_password(password), user_id))
            else:
                cur.execute('UPDATE users SET nama_user = %s, username = %s WHERE id_user = %s',
                            (nama_user, username, user_id))
            conn.commit()
            if current['username'] == session['username']:
                session['username'] = username
                session['nama_user'] = nama_user
            flash('Perubahan disimpan.', 'success')
    conn.close()
    return redirect(url_for('users'))


@app.route('/users/delete', methods=['POST'])
@login_required
def users_delete():
    user_id = request.form.get('id', type=int)
    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute('SELECT username FROM users WHERE id_user = %s', (user_id,))
        user = cur.fetchone()
        if user is None:
            flash('Pengguna tidak ditemukan.', 'danger')
        elif user['username'] == session['username']:
            flash('Akun yang sedang dipakai tidak bisa dihapus.', 'danger')
        else:
            cur.execute('DELETE FROM users WHERE id_user = %s', (user_id,))
            conn.commit()
            flash(f'Pengguna {user["username"]} dihapus.', 'success')
    conn.close()
    return redirect(url_for('users'))


# ---------------------------------------------------------------- dataset
def dataset_summary(rows):
    if not rows:
        return None
    years = []
    for row in rows:
        try:
            years.append(datetime.strptime(row['tanggal_bulan'].strip(), '%d %B %Y').year)
        except ValueError:
            pass
    produksi = [float(r['hasil_produksi']) for r in rows]
    return {
        'count': len(rows),
        'year_start': min(years) if years else None,
        'year_end': max(years) if years else None,
        'avg_produksi': sum(produksi) / len(produksi),
        'total_produksi': sum(produksi),
    }


@app.route('/dataset')
@login_required
def dataset():
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute('SELECT * FROM tb_dataset_produksi ORDER BY no_urut ASC')
            rows = cur.fetchall()
        conn.close()
    except pymysql.MySQLError as e:
        app.logger.error('Gagal memuat dataset: %s', e)
        flash('Gagal memuat dataset dari database.', 'danger')
        rows = []
    return render_template('dataset/index.html', datasets=rows, stats=dataset_summary(rows))


@app.route('/dataset/upload', methods=['POST'])
@login_required
def dataset_upload():
    file = request.files.get('file')
    if not file or not file.filename:
        flash('Pilih file CSV terlebih dahulu.', 'danger')
        return redirect(url_for('dataset'))
    if not file.filename.lower().endswith('.csv'):
        flash('Format file harus .csv.', 'danger')
        return redirect(url_for('dataset'))

    try:
        text = file.stream.read().decode('utf-8-sig')
    except UnicodeDecodeError:
        flash('File tidak bisa dibaca. Simpan ulang CSV dengan encoding UTF-8.', 'danger')
        return redirect(url_for('dataset'))

    reader = csv.reader(io.StringIO(text))
    next(reader, None)  # lewati header
    records, skipped = [], []
    for line_no, row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in row):
            continue
        try:
            records.append((int(row[0]), row[1].strip(), float(row[2]),
                            float(row[3]), int(row[4])))
        except (ValueError, IndexError):
            skipped.append(line_no)

    if not records:
        flash('Tidak ada baris valid di file tersebut. Periksa urutan kolom.', 'danger')
        return redirect(url_for('dataset'))

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            if request.form.get('replace') == '1':
                cur.execute('DELETE FROM tb_dataset_produksi')
            cur.executemany(
                'INSERT INTO tb_dataset_produksi '
                '(no_urut, tanggal_bulan, luas_lahan, hasil_produksi, jumlah_petani) '
                'VALUES (%s, %s, %s, %s, %s)', records)
        conn.commit()
    except pymysql.MySQLError as e:
        conn.rollback()
        app.logger.error('Upload dataset gagal: %s', e)
        flash('Gagal menyimpan data ke database.', 'danger')
        return redirect(url_for('dataset'))
    finally:
        conn.close()

    message = f'{len(records)} baris diimpor.'
    if skipped:
        shown = ', '.join(map(str, skipped[:10])) + ('…' if len(skipped) > 10 else '')
        message += f' {len(skipped)} baris dilewati karena formatnya tidak valid (baris {shown}).'
    flash(message, 'success')
    return redirect(url_for('dataset'))


@app.route('/dataset/delete/<int:dataset_id>', methods=['POST'])
@login_required
def dataset_delete(dataset_id):
    conn = get_db_connection()
    with conn.cursor() as cur:
        deleted = cur.execute('DELETE FROM tb_dataset_produksi WHERE id = %s', (dataset_id,))
    conn.commit()
    conn.close()
    flash('Baris dihapus.' if deleted else 'Baris tidak ditemukan.', 'success' if deleted else 'danger')
    return redirect(url_for('dataset'))


@app.route('/dataset/clear', methods=['POST'])
@login_required
def dataset_clear():
    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute('DELETE FROM tb_dataset_produksi')
    conn.commit()
    conn.close()
    flash('Semua data dihapus.', 'success')
    return redirect(url_for('dataset'))


@app.route('/dataset/export')
@login_required
def dataset_export():
    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute('SELECT no_urut, tanggal_bulan, luas_lahan, hasil_produksi, jumlah_petani '
                    'FROM tb_dataset_produksi ORDER BY no_urut ASC')
        rows = cur.fetchall()
    conn.close()
    return csv_response(
        [[r['no_urut'], r['tanggal_bulan'], r['luas_lahan'], r['hasil_produksi'], r['jumlah_petani']] for r in rows],
        ['No', 'Tanggal/Bulan', 'Luas Lahan (Hek)', 'Hasil Produksi (Ton)', 'Jumlah Petani (KK)'],
        'dataset_produksi.csv')


@app.route('/api/dataset/stats')
@login_required
def dataset_stats():
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute('SELECT * FROM tb_dataset_produksi')
            rows = cur.fetchall()
        conn.close()
    except pymysql.MySQLError as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500
    return jsonify({'status': 'success', 'data': dataset_summary(rows)})


# ---------------------------------------------------------------- analisis
@app.route('/analisis')
@login_required
def analisis():
    results = load_results()
    if results is None:
        return analysis_unavailable('analisis/index.html')
    return render_template('analisis/index.html', results=results,
                           history=history_series(), comparison=test_comparison())


@app.route('/api/analisis/summary')
@login_required
def analisis_summary_api():
    results = load_results()
    if results is None:
        return jsonify({'status': 'error', 'message': 'Hasil analisis belum tersedia'}), 404
    return jsonify({'status': 'success', 'data': {
        'best_method': results['best_method'],
        'total_records': results['total_records'],
        'linear_regression': results['lr'],
        'triple_exponential_smoothing': results['tes'],
        'prediction_period': results['future']['prediction_period'],
    }})


@app.route('/analisis/export/<export_type>')
@login_required
def export_analysis(export_type):
    results = load_results()
    if results is None:
        abort(404)
    if export_type == 'metrics':
        return csv_response(
            [[r['name'], r['lr'], r['tes'], r['winner']] for r in results['metric_rows']],
            ['Metrik', 'Regresi Linear', 'Triple Exponential Smoothing', 'Lebih kecil'],
            'metrik_evaluasi.csv')
    if export_type == 'summary':
        return Response(json.dumps(read_json('master_summary.json'), indent=2),
                        mimetype='application/json',
                        headers={'Content-Disposition': 'attachment; filename=ringkasan_analisis.json'})
    abort(404)


# ---------------------------------------------------------------- prediksi
@app.route('/prediksi')
@login_required
def prediksi():
    results = load_results()
    if results is None:
        return analysis_unavailable('prediksi/index.html')
    yearly = read_csv('data/yearly_future_analysis.csv').to_dict('records')
    return render_template('prediksi/index.html', results=results, history=history_series(),
                           future=future_predictions(), yearly=yearly)


@app.route('/prediksi/export')
@login_required
def prediksi_export():
    rows = future_predictions()
    return csv_response(
        [[r['Tanggal'], r['Linear_Regression'], r['Triple_Exp_Smoothing'], r['Selisih_LR_TES']] for r in rows],
        ['Tanggal', 'Regresi Linear (Ton)', 'TES (Ton)', 'Selisih LR - TES'],
        'prediksi_2025_2029.csv')


# ---------------------------------------------------------------- perbandingan
@app.route('/perbandingan')
@login_required
def perbandingan():
    results = load_results()
    if results is None:
        return analysis_unavailable('perbandingan/index.html')
    return render_template('perbandingan/index.html', results=results, comparison=test_comparison(),
                           error_stats=read_json('data/error_analysis.json'))


@app.route('/perbandingan/export')
@login_required
def export_comparison():
    rows = test_comparison()
    return csv_response(
        [[r['No'], r['Tanggal'], r['Actual'], r['Linear_Regression'], r['Triple_Exp_Smoothing'],
          r['Error_LR'], r['Error_TES']] for r in rows],
        ['No', 'Tanggal', 'Aktual (Ton)', 'Regresi Linear (Ton)', 'TES (Ton)', 'Error LR', 'Error TES'],
        'perbandingan_data_uji.csv')


# ---------------------------------------------------------------- tentang
@app.route('/tentang')
@login_required
def tentang():
    return render_template('tentang/index.html', results=load_results())


@app.errorhandler(400)
def bad_request(e):
    flash(e.description, 'danger')
    return redirect(request.referrer or url_for('homepage'))


@app.errorhandler(pymysql.MySQLError)
def database_error(e):
    app.logger.error('Kesalahan database: %s', e)
    flash('Operasi database gagal. Pastikan MySQL berjalan dan konfigurasi DB_* di .env benar.', 'danger')
    if request.endpoint == 'dashboard':
        return redirect(url_for('homepage'))
    return redirect(url_for('dashboard'))


if __name__ == '__main__':
    if not test_db_connection():
        print('Peringatan: database tidak terhubung. Halaman login, pengguna, dan dataset tidak akan berfungsi.')
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1')
