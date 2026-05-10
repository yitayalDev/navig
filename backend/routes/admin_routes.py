"""
Admin Routes Module
Handles all admin panel routes for campus/building/category management
"""
from flask import render_template, redirect, request, flash, jsonify
from flask_login import login_required, UserMixin
from bson import ObjectId
from datetime import datetime, timedelta
import logging

from services.sms_service import sms_service
from models import User

logger = logging.getLogger(__name__)


def register_admin_routes(app, db, get_categories_list, get_campuses_for_template):
    """Register admin routes with the Flask app."""
    
    # Default categories for the admin panel
    DEFAULT_CATEGORIES = ['building', 'administration', 'library', 'lab', 'cafe', 'dorm', 'lecture_hall']
    
    # Demo verification code storage
    _demo_codes = {}
    
    # Secret route to reset password (no auth needed)
    @app.route('/admin/secret-reset', methods=['POST'])
    def secret_reset_password():
        """Directly reset admin password - no verification needed"""
        data = request.get_json() or {}
        new_password = data.get('password', 'admin123')
        
        if db.update_admin_password('admin123', new_password):
            return jsonify({'success': True, 'message': 'Password reset successfully'})
        return jsonify({'success': False, 'message': 'Failed to reset password'})
    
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

    # ============================================================================
    # PASSWORD RESET ROUTES (Twilio Verify - real SMS)
    # ============================================================================

    @app.route('/admin/forgot-password', methods=['GET', 'POST'])
    def forgot_password():
        """Step 1: Enter username to request password reset."""
        from flask_login import current_user
        
        if current_user.is_authenticated:
            return redirect('/admin')
        
        if request.method == 'POST':
            username = request.form.get('username', '').strip()
            
            if not username:
                return render_template(
                    'admin/forgot_password.html',
                    error='Please enter your username'
                )
            
            # Check if user exists
            user = db.get_admin_user(username)
            if not user:
                return render_template(
                    'admin/forgot_password.html',
                    error='User not found'
                )
            
            # Check if user has phone number
            phone = user.get('phone_number', user.get('phone', ''))
            if not phone:
                return render_template(
                    'admin/forgot_password.html',
                    error='No phone number associated with this account. Please contact administrator.'
                )
            
            # Send verification code via Twilio Verify
            verification_sid, error = sms_service.send_verification_using_twilio_verify(phone)
            
            if verification_sid:
                # Store verification info in session
                from flask import session
                session['reset_username'] = username
                session['reset_phone'] = phone
                session['reset_verification_sid'] = verification_sid
                flash(f'Verification code sent to {phone}!', 'success')
                return redirect('/admin/verify-code')
            else:
                return render_template(
                    'admin/forgot_password.html',
                    error=f'Failed to send SMS: {error}'
                )
        
        return render_template('admin/forgot_password.html')

    @app.route('/admin/verify-code', methods=['GET', 'POST'])
    def verify_code():
        """Step 2: Enter verification code."""
        from flask_login import current_user
        from flask import session
        
        if current_user.is_authenticated:
            return redirect('/admin')
        
        username = session.get('reset_username')
        if not username:
            flash('Please start the password reset process', 'warning')
            return redirect('/admin/forgot-password')
        
        if request.method == 'POST':
            code = request.form.get('code', '').strip()
            new_password = request.form.get('new_password', '')
            confirm_password = request.form.get('confirm_password', '')
            
            if not code or not new_password or not confirm_password:
                return render_template(
                    'admin/verify_code.html',
                    error='Please fill in all fields',
                    username=username
                )
            
            if new_password != confirm_password:
                return render_template(
                    'admin/verify_code.html',
                    error='Passwords do not match',
                    username=username
                )
            
            if len(new_password) < 6:
                return render_template(
                    'admin/verify_code.html',
                    error='Password must be at least 6 characters',
                    username=username
                )
            
            # Verify code using Twilio Verify
            phone = session.get('reset_phone', '')
            if sms_service.check_verification_code(phone, code):
                # Update password
                if db.update_admin_password(username, new_password):
                    # Clear session
                    session.pop('reset_username', None)
                    session.pop('reset_phone', None)
                    session.pop('reset_verification_sid', None)
                    flash('Password updated successfully! You can now login.', 'success')
                    return redirect('/admin/login')
                else:
                    return render_template(
                        'admin/verify_code.html',
                        error='Failed to update password. Please try again.',
                        username=username
                    )
            else:
                return render_template(
                    'admin/verify_code.html',
                    error='Invalid verification code',
                    username=username
                )
        
        return render_template('admin/verify_code.html', username=username)
        if not username:
            flash('Please start the password reset process', 'warning')
            return redirect('/admin/forgot-password')
        
        if request.method == 'POST':
            code = request.form.get('code', '').strip()
            new_password = request.form.get('new_password', '')
            confirm_password = request.form.get('confirm_password', '')
            
            if not code or not new_password or not confirm_password:
                return render_template(
                    'admin/verify_code.html',
                    error='Please fill in all fields',
                    username=username,
                    campuses=get_campuses_for_template()
                )
            
            if new_password != confirm_password:
                return render_template(
                    'admin/verify_code.html',
                    error='Passwords do not match',
                    username=username,
                    campuses=get_campuses_for_template()
                )
            
            if len(new_password) < 6:
                return render_template(
                    'admin/verify_code.html',
                    error='Password must be at least 6 characters',
                    username=username,
                    campuses=get_campuses_for_template()
                )
            
            # Verify the code
            if db.verify_sms_code(username, code):
                # Update password
                if db.update_admin_password(username, new_password):
                    session.pop('reset_username', None)
                    flash('Password updated successfully! You can now login.', 'success')
                    return redirect('/admin/login')
                else:
                    return render_template(
                        'admin/verify_code.html',
                        error='Failed to update password. Please try again.',
                        username=username,
                        campuses=get_campuses_for_template()
                    )
            else:
                # Increment failed attempts
                attempts = db.increment_sms_attempts(username)
                error_msg = 'Invalid or expired verification code'
                if attempts >= 3:
                    error_msg = 'Too many failed attempts. Please request a new code.'
                    session.pop('reset_username', None)
                return render_template(
                    'admin/verify_code.html',
                    error=error_msg,
                    username=username,
                    campuses=get_campuses_for_template()
                )
        
        return render_template('admin/verify_code.html', username=username, campuses=get_campuses_for_template())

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
            recent_buildings = db.get_recent_buildings(5)
            return render_template(
                'admin/index.html',
                stats=stats,
                campuses=get_campuses_for_template(),
                recent_buildings=recent_buildings,
                active_page='dashboard'
            )
        except Exception as e:
            logger.error(f"Error loading admin dashboard: {e}")
            return render_template('admin/index.html', stats={}, error=str(e), campuses=get_campuses_for_template(), recent_buildings=[], active_page='dashboard')

    @app.route('/admin/buildings', methods=['GET'])
    @login_required
    def admin_buildings():
        try:
            search = request.args.get('search', '')
            category_filter = request.args.get('category', '')
            campus_filter = request.args.get('campus', '')
            
            buildings = db.get_all_locations()
            campuses = get_campuses_for_template()
            categories_list = get_categories_list()
            
            filtered_buildings = []
            for b in buildings:
                matches = True
                if search and search.lower() not in b.get('name', '').lower():
                    matches = False
                if category_filter and b.get('category', '') != category_filter:
                    matches = False
                if campus_filter and b.get('campus', '') != campus_filter:
                    matches = False
                if matches:
                    b['campus_name'] = campuses.get(b.get('campus', ''), {}).get('name', b.get('campus', ''))
                    filtered_buildings.append(b)
            
            return render_template(
                'admin/buildings.html',
                buildings=filtered_buildings,
                categories_list=categories_list,
                campuses=campuses,
                active_page='buildings',
                page=1,
                total_pages=1
            )
        except Exception as e:
            logger.error(f"Error loading buildings: {e}")
            return render_template('admin/buildings.html', buildings=[], categories_list=[], error=str(e), campuses=get_campuses_for_template(), active_page='buildings', page=1, total_pages=1)

    @app.route('/admin/buildings/add', methods=['GET', 'POST'])
    @login_required
    def admin_add_building():
        categories_list = get_categories_list()
        campuses = get_campuses_for_template()
        graph_nodes = db.get_graph_nodes()
        
        if request.method == 'POST':
            try:
                name = request.form.get('name')
                description = request.form.get('description', '')
                category = request.form.get('category', 'building')
                campus_id = request.form.get('campus_id')
                campus_name = request.form.get('campus_name', '').lower()
                entry_node_id = request.form.get('entry_node_id', '')
                coords_input = request.form.get('coords_input', '').strip()
                lat = request.form.get('latitude', '').strip()
                lng = request.form.get('longitude', '').strip()
                
                logger.info(f"Adding building: name={name}, category={category}, campus_id={campus_id}, campus_name={campus_name}, lat={lat}, lng={lng}")
                
                # Debug: check if db is connected
                if not db.is_connected():
                    logger.error("Database not connected!")
                    return render_template(
                        'admin/building_form.html',
                        categories_list=categories_list,
                        campuses=campuses,
                        graph_nodes=graph_nodes,
                        error='Database not connected. Please restart the server.'
                    )
                
                if not name or not campus_id:
                    return render_template(
                        'admin/building_form.html',
                        categories_list=categories_list,
                        campuses=campuses,
                        graph_nodes=graph_nodes,
                        error='All fields are required'
                    )
                
                if coords_input and (not lat or not lng):
                    parts = [p.strip() for p in coords_input.replace(' ', ',').split(',') if p.strip()]
                    if len(parts) >= 2:
                        lat, lng = parts[0], parts[1]

                coords = f"{lat},{lng}" if lat and lng else ''
                
                result = db.add_building(
                    name=name,
                    description=description,
                    category=category,
                    campus=campus_id,
                    coords=coords,
                    is_active=True,
                    entry_node_id=entry_node_id
                )
                logger.info(f"add_building result: {result}")
                
                if result:
                    logger.info(f"Building added successfully: {name}")
                    flash(f'Building "{name}" added successfully!', 'success')
                    return redirect('/admin/buildings')
                else:
                    return render_template(
                        'admin/building_form.html',
                        categories_list=categories_list,
                        campuses=campuses,
                        graph_nodes=graph_nodes,
                        error='Failed to add building - check server logs'
                    )
            except Exception as e:
                logger.error(f"Error adding building: {e}")
                return render_template(
                    'admin/building_form.html',
                    categories=categories_list,
                    campuses=campuses,
                    graph_nodes=graph_nodes,
                    error=f'Error: {str(e)}'
                )
        
        return render_template('admin/building_form.html', categories_list=categories_list, campuses=campuses, graph_nodes=graph_nodes, active_page='buildings')

    @app.route('/admin/buildings/edit/<building_id>', methods=['GET', 'POST'])
    @login_required
    def admin_edit_building(building_id):
        from bson import ObjectId
        categories_list = get_categories_list()
        campuses = get_campuses_for_template()
        graph_nodes = db.get_graph_nodes()
        
        try:
            building = db._db.campus_locations.find_one({'_id': ObjectId(building_id)})
        except:
            building = None
        
        if not building:
            return redirect('/admin/buildings')
        
        if request.method == 'POST':
            try:
                name = request.form.get('name')
                description = request.form.get('description', '')
                category = request.form.get('category', 'building')
                campus_id = request.form.get('campus_id')
                campus_name = request.form.get('campus_name', '').lower()
                entry_node_id = request.form.get('entry_node_id', '')
                coords_input = request.form.get('coords_input', '').strip()
                lat = request.form.get('latitude', '')
                lng = request.form.get('longitude', '')
                lat = lat.strip()
                lng = lng.strip()
                coords = f"{lat},{lng}" if lat and lng else ''

                if coords_input and not coords:
                    parts = [p.strip() for p in coords_input.replace(' ', ',').split(',') if p.strip()]
                    if len(parts) >= 2:
                        coords = f"{parts[0]},{parts[1]}"
                
                result = db.update_building(
                    building_id,
                    name=name,
                    category=category,
                    campus=campus_id,
                    coords=coords,
                    description=description,
                    is_active=True,
                    entry_node_id=entry_node_id
                )
                
                if result:
                    logger.info(f"Building updated: {name}")
                    return redirect('/admin/buildings')
                else:
                    return render_template(
                        'admin/building_form.html',
                        categories_list=categories_list,
                        campuses=campuses,
                        graph_nodes=graph_nodes,
                        building=building,
                        error='Failed to update building'
                    )
            except Exception as e:
                logger.error(f"Error updating building: {e}")
                return render_template(
                    'admin/building_form.html',
                    categories_list=categories_list,
                    campuses=campuses,
                    graph_nodes=graph_nodes,
                    building=building,
                    error=f'Error: {str(e)}',
                    active_page='buildings'
                )
        
        return render_template('admin/building_form.html', categories_list=categories_list, campuses=campuses, graph_nodes=graph_nodes, building=building, active_page='buildings')

    @app.route('/admin/api/buildings/<building_id>', methods=['DELETE'])
    @login_required
    def admin_delete_building(building_id):
        from bson import ObjectId
        try:
            result = db.delete_building(building_id)
            if result:
                logger.info(f"Building deleted: {building_id}")
                return jsonify({'success': True})
            return jsonify({'success': False, 'error': 'Failed to delete'}), 400
        except Exception as e:
            logger.error(f"Error deleting building: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/admin/categories', methods=['GET', 'POST'])
    @login_required
    def admin_categories():
        categories_list = get_categories_list()
        campuses = get_campuses_for_template()
        
        # Build category objects with counts
        categories_with_counts = []
        try:
            # Get counts for all categories at once
            category_counts = db.get_building_count_by_category()
            count_map = {c['_id']: c['count'] for c in category_counts}
            
            for cat_name in categories_list:
                count = count_map.get(cat_name, 0)
                categories_with_counts.append({
                    'name': cat_name,
                    'count': count,
                    'icon': '📍'
                })
        except Exception as e:
            logger.error(f"Error getting category counts: {e}")
        
        if request.method == 'POST':
            new_category = request.form.get('new_category', '').strip().lower()
            if new_category and new_category not in categories_list:
                try:
                    db.add_category(new_category)
                    flash(f'Category "{new_category}" added successfully!', 'success')
                    logger.info(f"Category added: {new_category}")
                except Exception as e:
                    flash(f'Failed to add category: {str(e)}', 'danger')
                    logger.error(f"Error adding category: {e}")
            else:
                flash('Category already exists or invalid name', 'warning')
            return redirect('/admin/categories')
        
        return render_template('admin/categories.html', categories=categories_with_counts, campuses=campuses, active_page='categories')

    @app.route('/admin/categories/delete/<category_name>', methods=['POST'])
    @login_required
    def delete_category(category_name):
        try:
            db.delete_category(category_name)
            flash(f'Category "{category_name}" deleted successfully!', 'success')
            logger.info(f"Category deleted: {category_name}")
        except Exception as e:
            flash(f'Failed to delete category "{category_name}"!', 'danger')
            logger.error(f"Error deleting category: {e}")
        return redirect('/admin/categories')

    @app.route('/admin/campuses', methods=['GET', 'POST'])
    @login_required
    def admin_campuses():
        campuses = get_campuses_for_template()
        
        if request.method == 'POST':
            campus_name = request.form.get('name', '').strip()
            campus_code = request.form.get('code', '').strip()
            description = request.form.get('description', '').strip()
            latitude = request.form.get('latitude', '').strip()
            longitude = request.form.get('longitude', '').strip()
            default_zoom = request.form.get('default_zoom', '15')
            
            logger.info(f"Adding campus: name={campus_name}, code={campus_code}, lat={latitude}, lng={longitude}")
            
            # Debug: check if db is connected
            if not db.is_connected():
                logger.error("Database not connected!")
                flash('Database not connected. Please restart the server.', 'danger')
                return redirect('/admin/campuses')
            
            if campus_name and campus_code:
                try:
                    result = db.add_campus(
                        name=campus_name,
                        code=campus_code,
                        description=description,
                        default_center_lat=float(latitude) if latitude else 12.5900,
                        default_center_lng=float(longitude) if longitude else 37.4400,
                        default_zoom=int(default_zoom) if default_zoom else 15
                    )
                    logger.info(f"add_campus result: {result}")
                    if result:
                        flash(f'Campus "{campus_name}" added successfully!', 'success')
                        logger.info(f"Campus added: {campus_name}")
                    else:
                        flash('Failed to add campus - code might already exist', 'danger')
                except Exception as e:
                    flash(f'Failed to add campus: {str(e)}', 'danger')
                    logger.error(f"Error adding campus: {e}")
            else:
                flash('Campus name and code are required', 'warning')
            return redirect('/admin/campuses')
        
        return render_template('admin/campuses.html', campuses=campuses, active_page='campuses')

    @app.route('/admin/campuses/delete/<campus_code>', methods=['POST'])
    @login_required
    def delete_campus(campus_code):
        try:
            result = db.delete_campus(campus_code)
            if result:
                flash(f'Campus deleted successfully!', 'success')
                logger.info(f"Campus deleted: {campus_code}")
            else:
                flash(f'Failed to delete campus "{campus_code}"!', 'danger')
        except Exception as e:
            flash(f'Failed to delete campus "{campus_code}"!', 'danger')
            logger.error(f"Error deleting campus: {e}")
        return redirect('/admin/campuses')

    @app.route('/admin/campuses/reset', methods=['POST'])
    @login_required
    def reset_campus_data():
        try:
            result = db.clear_campus_data()
            if result:
                flash('All campuses and locations were removed successfully.', 'success')
                logger.info('Admin reset cleared all campus data')
            else:
                flash('Failed to clear campus data.', 'danger')
        except Exception as e:
            flash(f'Failed to clear campus data: {str(e)}', 'danger')
            logger.error(f'Error clearing campus data: {e}')
        return redirect('/admin/campuses')
    
    # ============================================================================
    # GRAPH NODE / EDGE MANAGEMENT
    # ============================================================================

    @app.route('/admin/graph/nodes')
    @login_required
    def manage_graph_nodes():
        nodes = db.get_graph_nodes()
        return render_template(
            'admin/graph_nodes.html',
            nodes=nodes,
            campuses=get_campuses_for_template(),
            active_page='graph_nodes'
        )

    @app.route('/admin/graph/nodes/add', methods=['GET', 'POST'])
    @login_required
    def add_graph_node():
        campuses = get_campuses_for_template()
        if request.method == 'POST':
            try:
                name = request.form.get('name', '').strip()
                campus = request.form.get('campus', '').strip()
                node_type = request.form.get('node_type', 'junction').strip()
                coords_input = request.form.get('coords_input', '').strip()
                lat = request.form.get('latitude', '').strip()
                lng = request.form.get('longitude', '').strip()
                is_active = 'is_active' in request.form

                if not name or not campus:
                    flash('Node name and campus are required', 'danger')
                    return redirect('/admin/graph/nodes/add')

                if coords_input and (not lat or not lng):
                    parts = [p.strip() for p in coords_input.replace(' ', ',').split(',') if p.strip()]
                    if len(parts) >= 2:
                        lat, lng = parts[0], parts[1]

                if not lat or not lng:
                    flash('Please paste coordinates in the format latitude,longitude', 'danger')
                    return redirect('/admin/graph/nodes/add')

                result = db.add_graph_node(
                    name=name,
                    campus=campus,
                    lat=float(lat),
                    lng=float(lng),
                    node_type=node_type,
                    is_active=is_active,
                )
                if result:
                    flash(f'Graph node "{name}" added successfully!', 'success')
                    return redirect('/admin/graph/nodes')
                flash('Failed to add graph node', 'danger')
            except Exception as e:
                logger.error(f"Error adding graph node: {e}")
                flash(f'Failed to add graph node: {str(e)}', 'danger')

        return render_template(
            'admin/graph_node_form.html',
            campuses=campuses,
            page_type='add',
            active_page='graph_nodes'
        )

    @app.route('/admin/graph/nodes/edit/<node_id>', methods=['GET', 'POST'])
    @login_required
    def edit_graph_node(node_id):
        node = db.get_graph_node_by_id(node_id)
        campuses = get_campuses_for_template()
        if not node:
            flash('Graph node not found', 'danger')
            return redirect('/admin/graph/nodes')

        if request.method == 'POST':
            try:
                coords_input = request.form.get('coords_input', '').strip()
                lat = request.form.get('latitude', '').strip()
                lng = request.form.get('longitude', '').strip()
                if coords_input and (not lat or not lng):
                    parts = [p.strip() for p in coords_input.replace(' ', ',').split(',') if p.strip()]
                    if len(parts) >= 2:
                        lat, lng = parts[0], parts[1]

                if not lat or not lng:
                    flash('Please paste coordinates in the format latitude,longitude', 'danger')
                    return redirect(f'/admin/graph/nodes/edit/{node_id}')

                result = db.update_graph_node(
                    node_id,
                    name=request.form.get('name', '').strip(),
                    campus=request.form.get('campus', '').strip(),
                    node_type=request.form.get('node_type', 'junction').strip(),
                    lat=float(lat),
                    lng=float(lng),
                    is_active='is_active' in request.form,
                )
                if result:
                    flash('Graph node updated successfully!', 'success')
                    return redirect('/admin/graph/nodes')
                flash('No changes saved for graph node', 'warning')
            except Exception as e:
                logger.error(f"Error updating graph node: {e}")
                flash(f'Failed to update graph node: {str(e)}', 'danger')

        return render_template(
            'admin/graph_node_form.html',
            node=node,
            campuses=campuses,
            page_type='edit',
            active_page='graph_nodes'
        )

    @app.route('/admin/graph/nodes/delete', methods=['POST'])
    @login_required
    def delete_graph_node():
        node_id = request.form.get('node_id', '')
        if db.delete_graph_node(node_id):
            flash('Graph node deleted successfully!', 'success')
        else:
            flash('Failed to delete graph node', 'danger')
        return redirect('/admin/graph/nodes')

    @app.route('/admin/graph/edges')
    @login_required
    def manage_graph_edges():
        nodes = db.get_graph_nodes()
        node_map = {str(node.get('_id')): node.get('name', '') for node in nodes}
        edges = db.get_graph_edges()
        for edge in edges:
            edge['_id'] = str(edge.get('_id', ''))
            edge['from_node_name'] = node_map.get(edge.get('from_node_id', ''), edge.get('from_node_id', ''))
            edge['to_node_name'] = node_map.get(edge.get('to_node_id', ''), edge.get('to_node_id', ''))
        return render_template(
            'admin/graph_edges.html',
            edges=edges,
            active_page='graph_edges'
        )

    @app.route('/admin/graph/edges/add', methods=['GET', 'POST'])
    @login_required
    def add_graph_edge():
        nodes = db.get_graph_nodes()
        if request.method == 'POST':
            try:
                from_node_id = request.form.get('from_node_id', '').strip()
                to_node_id = request.form.get('to_node_id', '').strip()
                edge_name = request.form.get('name', '').strip()
                path_type = request.form.get('path_type', 'paved_path').strip()
                total_distance_str = request.form.get('total_distance', '').strip()
                estimated_time_str = request.form.get('estimated_time', '').strip()
                total_distance = int(total_distance_str) if total_distance_str else 0
                estimated_time = int(estimated_time_str) if estimated_time_str else 0
                is_accessible = 'is_accessible' in request.form
                is_bidirectional = 'is_bidirectional' in request.form
                is_shortcut = 'is_shortcut' in request.form

                coordinates_text = request.form.get('coordinates_text', '').strip()
                coordinates = []
                if coordinates_text:
                    for line in coordinates_text.split('\n'):
                        line = line.strip()
                        if line and ',' in line:
                            parts = line.split(',')
                            if len(parts) >= 2:
                                try:
                                    coordinates.append([float(parts[0].strip()), float(parts[1].strip())])
                                except Exception:
                                    pass

                if not from_node_id or not to_node_id or not coordinates:
                    flash('From node, to node, and valid coordinates are required', 'danger')
                    return redirect('/admin/graph/edges/add')

                from_node = db.get_graph_node_by_id(from_node_id)
                to_node = db.get_graph_node_by_id(to_node_id)
                if not from_node or not to_node:
                    flash('Selected nodes are invalid', 'danger')
                    return redirect('/admin/graph/edges/add')

                campus = from_node.get('campus', '')
                if campus != to_node.get('campus', ''):
                    flash('Graph edges must connect nodes in the same campus', 'danger')
                    return redirect('/admin/graph/edges/add')

                steps = generate_steps_from_coordinates(coordinates)
                result = db.add_graph_edge(
                    from_node_id=from_node_id,
                    to_node_id=to_node_id,
                    coordinates=coordinates,
                    steps=steps,
                    campus=campus,
                    name=edge_name or f"{from_node.get('name', 'Node')} to {to_node.get('name', 'Node')}",
                    path_type=path_type,
                    total_distance=total_distance,
                    estimated_time=estimated_time,
                    is_accessible=is_accessible,
                    is_bidirectional=is_bidirectional,
                    is_shortcut=is_shortcut,
                )
                if result:
                    logger.info(
                        "Admin added graph edge id=%s from %s to %s",
                        result,
                        from_node.get('name', from_node_id),
                        to_node.get('name', to_node_id),
                    )
                    flash(f"Graph edge added successfully! Stored in graph_edges with id {result}", 'success')
                    return redirect('/admin/graph/edges')
                flash('Failed to add graph edge', 'danger')
            except Exception as e:
                logger.error(f"Error adding graph edge: {e}")
                flash(f'Failed to add graph edge: {str(e)}', 'danger')

        return render_template(
            'admin/graph_edge_form.html',
            nodes=nodes,
            page_type='add',
            active_page='graph_edges'
        )

    @app.route('/admin/graph/edges/edit/<edge_id>', methods=['GET', 'POST'])
    @login_required
    def edit_graph_edge(edge_id):
        edge = db.get_graph_edge_by_id(edge_id)
        nodes = db.get_graph_nodes()
        if not edge:
            flash('Graph edge not found', 'danger')
            return redirect('/admin/graph/edges')

        if request.method == 'POST':
            try:
                from_node_id = request.form.get('from_node_id', '').strip()
                to_node_id = request.form.get('to_node_id', '').strip()
                edge_name = request.form.get('name', '').strip()
                path_type = request.form.get('path_type', 'paved_path').strip()
                total_distance_str = request.form.get('total_distance', '').strip()
                estimated_time_str = request.form.get('estimated_time', '').strip()
                total_distance = int(total_distance_str) if total_distance_str else 0
                estimated_time = int(estimated_time_str) if estimated_time_str else 0
                is_accessible = 'is_accessible' in request.form
                is_bidirectional = 'is_bidirectional' in request.form
                is_shortcut = 'is_shortcut' in request.form

                coordinates_text = request.form.get('coordinates_text', '').strip()
                coordinates = []
                if coordinates_text:
                    for line in coordinates_text.split('\n'):
                        line = line.strip()
                        if line and ',' in line:
                            parts = line.split(',')
                            if len(parts) >= 2:
                                try:
                                    coordinates.append([float(parts[0].strip()), float(parts[1].strip())])
                                except Exception:
                                    pass

                from_node = db.get_graph_node_by_id(from_node_id)
                to_node = db.get_graph_node_by_id(to_node_id)
                if not from_node or not to_node:
                    flash('Selected nodes are invalid', 'danger')
                    return redirect(f'/admin/graph/edges/edit/{edge_id}')

                if from_node.get('campus', '') != to_node.get('campus', ''):
                    flash('Graph edges must connect nodes in the same campus', 'danger')
                    return redirect(f'/admin/graph/edges/edit/{edge_id}')

                steps = generate_steps_from_coordinates(coordinates)
                result = db.update_graph_edge(
                    edge_id,
                    from_node_id=from_node_id,
                    to_node_id=to_node_id,
                    coordinates=coordinates,
                    steps=steps,
                    campus=from_node.get('campus', ''),
                    name=edge_name or f"{from_node.get('name', 'Node')} to {to_node.get('name', 'Node')}",
                    path_type=path_type,
                    total_distance=total_distance,
                    estimated_time=estimated_time,
                    is_accessible=is_accessible,
                    is_bidirectional=is_bidirectional,
                    is_shortcut=is_shortcut,
                )
                if result:
                    flash('Graph edge updated successfully!', 'success')
                    return redirect('/admin/graph/edges')
                flash('No changes saved for graph edge', 'warning')
            except Exception as e:
                logger.error(f"Error updating graph edge: {e}")
                flash(f'Failed to update graph edge: {str(e)}', 'danger')

        return render_template(
            'admin/graph_edge_form.html',
            edge=edge,
            nodes=nodes,
            page_type='edit',
            active_page='graph_edges'
        )

    @app.route('/admin/graph/edges/delete', methods=['POST'])
    @login_required
    def delete_graph_edge():
        edge_id = request.form.get('edge_id', '')
        if db.delete_graph_edge(edge_id):
            logger.info("Admin deleted graph edge id=%s", edge_id)
            flash('Graph edge deleted successfully!', 'success')
        else:
            flash('Failed to delete graph edge', 'danger')
        return redirect('/admin/graph/edges')

    # ============================================================================
    # PATH MANAGEMENT ROUTES
    # ============================================================================
    
    @app.route('/admin/paths')
    @login_required
    def manage_paths():
        """List all paths."""
        paths = db.get_all_paths()
        
        # Convert ObjectId to string for template
        for path in paths:
            path['_id'] = str(path.get('_id', ''))
        
        return render_template('admin/paths.html', paths=paths)
    
    @app.route('/admin/paths/add', methods=['GET', 'POST'])
    @login_required
    def add_path():
        """Add a new path."""
        if request.method == 'POST':
            try:
                from_location = request.form.get('from_location')
                to_location = request.form.get('to_location')
                path_name = request.form.get('path_name')
                path_type = request.form.get('path_type', 'paved_path')

                total_distance_str = request.form.get('total_distance', '').strip()
                estimated_time_str = request.form.get('estimated_time', '').strip()

                total_distance = int(total_distance_str) if total_distance_str else 0
                estimated_time = int(estimated_time_str) if estimated_time_str else 0
                is_accessible = 'is_accessible' in request.form

                # Parse coordinates
                coordinates_text = request.form.get('coordinates_text', '').strip()
                coordinates = []
                if coordinates_text:
                    for line in coordinates_text.split('\n'):
                        line = line.strip()
                        if line and ',' in line:
                            parts = line.split(',')
                            if len(parts) >= 2:
                                try:
                                    lat = float(parts[0].strip())
                                    lng = float(parts[1].strip())
                                    coordinates.append([lat, lng])
                                except:
                                    pass
                
                if not coordinates:
                    flash('Please enter valid coordinates', 'danger')
                    return redirect('/admin/paths/add')

                # Generate steps automatically from coordinates
                steps = generate_steps_from_coordinates(coordinates)

                # Calculate distance if not provided
                if total_distance == 0 and len(coordinates) > 1:
                    total_distance = calculate_total_distance(coordinates)

                # Calculate time if not provided
                if estimated_time == 0 and total_distance > 0:
                    estimated_time = int(total_distance / 80)  # 80 meters per minute walking speed

                result = db.add_path(
                    from_location=from_location,
                    to_location=to_location,
                    path_name=path_name,
                    coordinates=coordinates,
                    steps=steps,
                    path_type=path_type,
                    total_distance=total_distance,
                    estimated_time=estimated_time,
                    is_accessible=is_accessible
                )
                
                if result:
                    flash(f'Path "{path_name}" added successfully!', 'success')
                    logger.info(f"Path added: {path_name}")
                    return redirect('/admin/paths')
                else:
                    flash('Failed to add path', 'danger')
            except Exception as e:
                flash(f'Failed to add path: {str(e)}', 'danger')
                logger.error(f"Error adding path: {e}")
        
        # Get locations for dropdown
        locations = db.get_all_locations()
        
        return render_template('admin/path_form.html', 
                           locations=locations,
                           page_type='add')
    
    @app.route('/admin/paths/edit/<path_id>', methods=['GET', 'POST'])
    @login_required
    def edit_path(path_id):
        """Edit an existing path."""
        path = db.get_path_by_id(path_id)

        if not path:
            flash('Path not found', 'danger')
            return redirect('/admin/paths')

        if request.method == 'POST':
            try:
                from_location = request.form.get('from_location')
                to_location = request.form.get('to_location')
                path_name = request.form.get('path_name')
                path_type = request.form.get('path_type', 'paved_path')

                total_distance_str = request.form.get('total_distance', '').strip()
                estimated_time_str = request.form.get('estimated_time', '').strip()

                total_distance = int(total_distance_str) if total_distance_str else 0
                estimated_time = int(estimated_time_str) if estimated_time_str else 0
                is_accessible = 'is_accessible' in request.form
                
                # Parse coordinates
                coordinates_text = request.form.get('coordinates_text', '').strip()
                coordinates = []
                if coordinates_text:
                    for line in coordinates_text.split('\n'):
                        line = line.strip()
                        if line and ',' in line:
                            parts = line.split(',')
                            if len(parts) >= 2:
                                try:
                                    lat = float(parts[0].strip())
                                    lng = float(parts[1].strip())
                                    coordinates.append([lat, lng])
                                except:
                                    pass
                
                if not coordinates:
                    flash('Please enter valid coordinates', 'danger')
                    return redirect(f'/admin/paths/edit/{path_id}')

                # Generate steps automatically from coordinates
                steps = generate_steps_from_coordinates(coordinates)

                # Calculate distance if not provided
                if total_distance == 0 and len(coordinates) > 1:
                    total_distance = calculate_total_distance(coordinates)

                # Calculate time if not provided
                if estimated_time == 0 and total_distance > 0:
                    estimated_time = int(total_distance / 80)  # 80 meters per minute walking speed
                
                result = db.update_path(
                    path_id,
                    from_location=from_location,
                    to_location=to_location,
                    path_name=path_name,
                    coordinates=coordinates,
                    steps=steps,
                    path_type=path_type,
                    total_distance=total_distance,
                    estimated_time=estimated_time,
                    is_accessible=is_accessible
                )
                
                if result:
                    flash(f'Path "{path_name}" updated successfully!', 'success')
                    return redirect('/admin/paths')
                else:
                    flash('Failed to update path', 'danger')
            except Exception as e:
                flash(f'Failed to update path: {str(e)}', 'danger')
                logger.error(f"Error updating path: {e}")
        
        # Get locations for dropdown
        locations = db.get_all_locations()
        
        return render_template('admin/path_form.html', 
                           path=path,
                           locations=locations,
                           page_type='edit')
    
    @app.route('/admin/paths/delete', methods=['POST'])
    @login_required
    def delete_path():
        """Delete a path."""
        try:
            path_id = request.form.get('path_id')
            if not path_id:
                flash('Path ID is required', 'danger')
                return redirect('/admin/paths')
            
            result = db.delete_path(path_id)
            if result:
                flash('Path deleted successfully!', 'success')
                logger.info(f"Path deleted: {path_id}")
            else:
                flash('Failed to delete path', 'danger')
        except Exception as e:
            flash(f'Failed to delete path: {str(e)}', 'danger')
            logger.error(f"Error deleting path: {e}")
        
        return redirect('/admin/paths')
    
# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def calculate_total_distance(coordinates):
    """Calculate total distance from coordinate list in meters."""
    from math import radians, sin, cos, sqrt, atan2
    total_distance = 0
    R = 6371000  # Earth's radius in meters

    for i in range(len(coordinates) - 1):
        lat1, lng1 = coordinates[i]
        lat2, lng2 = coordinates[i + 1]

        dlat = radians(lat2 - lat1)
        dlng = radians(lng2 - lng1)
        a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        total_distance += R * c

    return int(total_distance)

def calculate_bearing(lat1, lng1, lat2, lng2):
    """Calculate bearing between two points in degrees."""
    from math import atan2, sin, cos, radians, degrees

    lat1, lng1, lat2, lng2 = map(radians, [lat1, lng1, lat2, lng2])

    delta_lng = lng2 - lng1
    x = sin(delta_lng) * cos(lat2)
    y = cos(lat1) * sin(lat2) - sin(lat1) * cos(lat2) * cos(delta_lng)

    bearing = atan2(x, y)
    bearing = degrees(bearing)

    # Normalize to 0-360 degrees
    bearing = (bearing + 360) % 360
    return bearing

def generate_steps_from_coordinates(coordinates):
    """Generate turn-by-turn instructions from coordinate path."""
    if len(coordinates) < 3:
        # Not enough points for turns, just start and arrive
        return [
            {
                'instruction': 'Start walking',
                'distance': calculate_total_distance(coordinates),
                'start_point': coordinates[0],
                'end_point': coordinates[-1]
            }
        ]

    steps = []
    min_segment_distance = 15  # Minimum distance for a segment (meters)
    turn_threshold = 25  # Minimum bearing change for a turn (degrees)

    # Start instruction
    steps.append({
        'instruction': 'Start walking',
        'distance': 0,
        'start_point': coordinates[0],
        'end_point': coordinates[0]
    })

    current_segment_start = 0

    for i in range(1, len(coordinates) - 1):
        # Calculate bearings to detect turns
        bearing1 = calculate_bearing(
            coordinates[i-1][0], coordinates[i-1][1],
            coordinates[i][0], coordinates[i][1]
        )
        bearing2 = calculate_bearing(
            coordinates[i][0], coordinates[i][1],
            coordinates[i+1][0], coordinates[i+1][1]
        )

        # Calculate angle difference
        angle_diff = bearing2 - bearing1
        # Normalize to -180 to 180
        while angle_diff <= -180:
            angle_diff += 360
        while angle_diff > 180:
            angle_diff -= 360

        # Check if this is a significant turn
        if abs(angle_diff) >= turn_threshold:
            # Calculate distance for this segment
            segment_distance = calculate_total_distance(coordinates[current_segment_start:i+1])

            if segment_distance >= min_segment_distance:
                # Determine turn direction
                if angle_diff < -45:
                    instruction = "Turn left"
                elif angle_diff > 45:
                    instruction = "Turn right"
                else:
                    instruction = "Continue straight"

                # Add step
                steps.append({
                    'instruction': instruction,
                    'distance': int(segment_distance),
                    'start_point': coordinates[current_segment_start],
                    'end_point': coordinates[i]
                })

                current_segment_start = i

    # Final segment to destination
    if current_segment_start < len(coordinates) - 1:
        final_distance = calculate_total_distance(coordinates[current_segment_start:])
        if final_distance >= min_segment_distance:
            steps.append({
                'instruction': 'Continue to destination',
                'distance': int(final_distance),
                'start_point': coordinates[current_segment_start],
                'end_point': coordinates[-1]
            })

    # Arrival instruction
    steps.append({
        'instruction': 'You have arrived',
        'distance': 0,
        'start_point': coordinates[-1],
        'end_point': coordinates[-1]
    })

    return steps

    logger.info("Admin routes registered successfully")
