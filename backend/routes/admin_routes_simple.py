"""
Admin Routes Module
Simple admin panel with login and dashboard
"""
from flask import render_template, redirect, request, flash
from flask_login import login_required
import logging

from models import User

logger = logging.getLogger(__name__)


def register_admin_routes(app, db, get_categories_list, get_campuses_for_template):
    """Register simple admin routes with the Flask app."""
    
    @app.route('/admin/login', methods=['GET', 'POST'])
    def login():
        from flask_login import current_user, login_user

        if current_user.is_authenticated:
            return redirect('/admin')

        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')

            if not username or not password:
                flash('Please enter both username and password', 'error')
                return redirect('/admin/login')

            user = db.get_admin_user(username)
            if user and user.get('password') and app.bcrypt.check_password_hash(user['password'], password):
                user_obj = User(str(user['_id']), user['username'])
                login_user(user_obj)
                next_page = request.args.get('next')
                return redirect(next_page or '/admin')
            else:
                flash('Invalid username or password', 'error')
                return redirect('/admin/login')

        return render_template('admin/login.html')

    @app.route('/admin/logout')
    @login_required
    def logout():
        from flask_login import logout_user
        logout_user()
        flash('You have been logged out', 'info')
        return redirect('/admin/login')

    @app.route('/admin', methods=['GET'])
    @login_required
    def admin_dashboard():
        try:
            stats = {
                'total_buildings': db.get_locations_count(),
                'total_campuses': len(db.get_all_campuses()),
                'total_categories': len(get_categories_list()),
                'total_users': len(db.get_all_users())
            }
            return render_template(
                'admin/index.html',
                stats=stats,
                active_page='dashboard'
            )
        except Exception as e:
            logger.error(f"Error loading admin dashboard: {e}")
            return render_template('admin/index.html', stats={}, error=str(e), active_page='dashboard')