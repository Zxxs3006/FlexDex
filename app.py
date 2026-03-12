"""
FlexDex - Pokémon Card Scanner & Collection Tracker
Web Deployment Version with Ranking System & Regional Pokédex
"""

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from config import Config
from database import db, init_db, User, Card, Binder, UserCard, Achievement, RANKS, REGIONAL_DEXES
from scanner import CardLookup
import json
import os

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'

# Initialize database
init_db(app)

# Initialize card lookup
card_lookup = CardLookup(app.config.get('POKEMON_TCG_API_KEY', ''))


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Context processor to make RANKS and REGIONAL_DEXES available in all templates
@app.context_processor
def inject_globals():
    return {
        'RANKS': RANKS,
        'REGIONAL_DEXES': REGIONAL_DEXES,
        'app_name': 'FlexDex'
    }


# ============== Page Routes ==============

@app.route('/')
def index():
    """Home page."""
    # Get top trainers for leaderboard
    top_trainers = User.query.order_by(User.total_cards.desc()).limit(5).all()
    return render_template('index.html', top_trainers=top_trainers)


@app.route('/scanner')
def scanner():
    """Card scanner page with PokéLens."""
    return render_template('scanner.html')


@app.route('/search')
def search():
    """Search results page."""
    query = request.args.get('q', '').strip()

    if not query:
        return render_template('search.html', query='', cards=[])

    raw_cards = card_lookup.search_fuzzy(query, limit=20)
    cards = [card_lookup.format_card_data(c) for c in raw_cards]

    return render_template('search.html', query=query, cards=cards)


@app.route('/card/<card_id>')
def card_details(card_id):
    """Card details page."""
    raw_card = card_lookup.get_card_by_id(card_id)

    if not raw_card:
        flash('Card not found', 'error')
        return redirect(url_for('index'))

    card = card_lookup.format_card_data(raw_card)
    return render_template('card_details.html', card=card)


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login page."""
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            login_user(user)
            flash('Welcome back, {}!'.format(user.username), 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        else:
            flash('Invalid username or password', 'error')

    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration page."""
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        errors = []

        if len(username) < 3:
            errors.append('Username must be at least 3 characters')

        if User.query.filter_by(username=username).first():
            errors.append('Username already taken')

        if User.query.filter_by(email=email).first():
            errors.append('Email already registered')

        if len(password) < 6:
            errors.append('Password must be at least 6 characters')

        if password != confirm_password:
            errors.append('Passwords do not match')

        if errors:
            for error in errors:
                flash(error, 'error')
            return render_template('register.html')

        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        # Create default binder
        default_binder = Binder(name='My Collection', user_id=user.id, description='Default binder')
        db.session.add(default_binder)

        # First achievement
        achievement = Achievement(
            user_id=user.id,
            achievement_type='milestone',
            achievement_name='Welcome to FlexDex!',
            details=json.dumps({'message': 'Started your trainer journey'})
        )
        db.session.add(achievement)
        db.session.commit()

        flash('Registration successful! Welcome to FlexDex, Trainer!', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/logout')
@login_required
def logout():
    """Log out user."""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


@app.route('/profile')
@app.route('/profile/<username>')
def profile(username=None):
    """User profile page."""
    if username:
        user = User.query.filter_by(username=username).first_or_404()
    elif current_user.is_authenticated:
        user = current_user
    else:
        flash('Please log in to view your profile', 'info')
        return redirect(url_for('login'))

    # Get user stats
    rank = user.get_rank()
    next_rank = user.get_next_rank()
    rank_progress = user.get_rank_progress()
    regional_progress = user.get_regional_progress()
    achievements = Achievement.query.filter_by(user_id=user.id).order_by(Achievement.achieved_at.desc()).limit(10).all()

    # Recent cards
    recent_cards = UserCard.query.filter_by(user_id=user.id).order_by(UserCard.added_at.desc()).limit(6).all()

    return render_template('profile.html',
                         profile_user=user,
                         rank=rank,
                         next_rank=next_rank,
                         rank_progress=rank_progress,
                         regional_progress=regional_progress,
                         achievements=achievements,
                         recent_cards=recent_cards)


@app.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    """Edit profile page."""
    if request.method == 'POST':
        current_user.bio = request.form.get('bio', '')[:500]
        current_user.favorite_pokemon = request.form.get('favorite_pokemon', '')[:100]
        db.session.commit()
        flash('Profile updated!', 'success')
        return redirect(url_for('profile'))

    return render_template('edit_profile.html')


@app.route('/pokedex')
@login_required
def pokedex():
    """Regional Pokédex progress page."""
    regional_progress = current_user.get_regional_progress()
    return render_template('pokedex.html', regional_progress=regional_progress)


@app.route('/pokedex/<region>')
@login_required
def regional_dex(region):
    """View specific regional Pokédex."""
    if region not in REGIONAL_DEXES:
        flash('Invalid region', 'error')
        return redirect(url_for('pokedex'))

    region_info = REGIONAL_DEXES[region]
    start, end = region_info['range']

    # Get user's cards in this region
    user_cards = UserCard.query.filter_by(user_id=current_user.id).all()
    owned_pokemon = {}
    for uc in user_cards:
        if uc.card.national_dex and start <= uc.card.national_dex <= end:
            dex_num = uc.card.national_dex
            if dex_num not in owned_pokemon:
                owned_pokemon[dex_num] = uc.card

    progress = current_user.get_regional_progress()[region]

    return render_template('regional_dex.html',
                         region=region,
                         region_info=region_info,
                         progress=progress,
                         owned_pokemon=owned_pokemon,
                         dex_range=range(start, end + 1))


@app.route('/leaderboard')
def leaderboard():
    """Global leaderboard."""
    # Top collectors by total cards
    top_collectors = User.query.order_by(User.total_cards.desc()).limit(50).all()

    # Top by collection value
    top_value = User.query.order_by(User.collection_value.desc()).limit(10).all()

    return render_template('leaderboard.html',
                         top_collectors=top_collectors,
                         top_value=top_value)


@app.route('/binder')
@login_required
def binder():
    """User's card collection."""
    binder_id = request.args.get('binder_id', type=int)

    binders = Binder.query.filter_by(user_id=current_user.id).all()
    current_binder = None

    if binder_id:
        current_binder = Binder.query.filter_by(id=binder_id, user_id=current_user.id).first()
        cards = UserCard.query.filter_by(user_id=current_user.id, binder_id=binder_id).all()
    else:
        cards = UserCard.query.filter_by(user_id=current_user.id).all()

    return render_template('binder.html', cards=cards, binders=binders, current_binder=current_binder)


@app.route('/binder/create', methods=['POST'])
@login_required
def create_binder():
    """Create a new binder."""
    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()

    if not name:
        flash('Binder name is required', 'error')
        return redirect(url_for('binder'))

    binder = Binder(name=name, description=description, user_id=current_user.id)
    db.session.add(binder)
    db.session.commit()

    flash('Binder created successfully!', 'success')
    return redirect(url_for('binder', binder_id=binder.id))


@app.route('/analytics')
@login_required
def analytics():
    """Collection analytics page."""
    user_cards = UserCard.query.filter_by(user_id=current_user.id).all()
    binders = Binder.query.filter_by(user_id=current_user.id).all()

    stats = {
        'total_cards': current_user.total_cards,
        'unique_cards': len(user_cards),
        'total_binders': len(binders),
        'total_value': current_user.collection_value,
        'most_valuable': None,
        'strongest': None,
        'rarest': None,
        'type_distribution': {},
        'recent_cards': []
    }

    if user_cards:
        for uc in user_cards:
            card = uc.card
            if card.price_market and (not stats['most_valuable'] or
                    card.price_market > stats['most_valuable'].price_market):
                stats['most_valuable'] = card

            if card.hp and (not stats['strongest'] or card.hp > stats['strongest'].hp):
                stats['strongest'] = card

            if card.types:
                try:
                    types = json.loads(card.types) if isinstance(card.types, str) else card.types
                    for t in types:
                        stats['type_distribution'][t] = stats['type_distribution'].get(t, 0) + uc.quantity
                except:
                    pass

        rarity_order = ['Common', 'Uncommon', 'Rare', 'Rare Holo', 'Rare Holo EX',
                       'Rare Holo GX', 'Rare Holo V', 'Rare VMAX', 'Rare VSTAR',
                       'Rare Ultra', 'Rare Secret', 'Rare Rainbow', 'Rare Shiny']
        for uc in user_cards:
            if uc.card.rarity:
                if not stats['rarest']:
                    stats['rarest'] = uc.card
                elif uc.card.rarity in rarity_order and stats['rarest'].rarity in rarity_order:
                    if rarity_order.index(uc.card.rarity) > rarity_order.index(stats['rarest'].rarity):
                        stats['rarest'] = uc.card

        recent = sorted(user_cards, key=lambda x: x.added_at, reverse=True)[:6]
        stats['recent_cards'] = [uc.card for uc in recent]

    return render_template('analytics.html', stats=stats)


@app.route('/add_to_binder', methods=['POST'])
@login_required
def add_to_binder():
    """Add card to binder (form submission)."""
    card_id = request.form.get('card_id')

    if not card_id:
        flash('No card specified', 'error')
        return redirect(url_for('scanner'))

    card = get_or_create_card(card_id)

    if not card:
        flash('Card not found', 'error')
        return redirect(url_for('scanner'))

    old_total = current_user.total_cards

    user_card = UserCard.query.filter_by(user_id=current_user.id, card_id=card.id).first()

    if user_card:
        user_card.quantity += 1
    else:
        user_card = UserCard(user_id=current_user.id, card_id=card.id)
        db.session.add(user_card)

    db.session.commit()

    # Update user stats and check for rank up
    current_user.update_stats()
    check_achievements(current_user, old_total)

    flash('{} added to your collection!'.format(card.name), 'success')
    return redirect(url_for('binder'))


# ============== API Routes ==============

@app.route('/api/search')
def api_search():
    """Search cards API."""
    query = request.args.get('q', '').strip()

    if len(query) < 2:
        return jsonify({'success': False, 'error': 'Query too short'})

    raw_cards = card_lookup.search_fuzzy(query, limit=10)
    cards = [card_lookup.format_card_data(c) for c in raw_cards]

    return jsonify({'success': True, 'cards': cards})


@app.route('/api/card/<card_id>')
def api_card(card_id):
    """Get card details API."""
    raw_card = card_lookup.get_card_by_id(card_id)

    if not raw_card:
        return jsonify({'success': False, 'error': 'Card not found'})

    card = card_lookup.format_card_data(raw_card)
    return jsonify({'success': True, 'card': card})


@app.route('/api/binder/add', methods=['POST'])
@login_required
def api_add_to_binder():
    """Add card to binder API."""
    data = request.get_json()

    if not data or 'card_id' not in data:
        return jsonify({'success': False, 'error': 'No card specified'})

    card = get_or_create_card(data['card_id'])

    if not card:
        return jsonify({'success': False, 'error': 'Card not found'})

    old_total = current_user.total_cards
    old_rank = current_user.get_rank()

    binder_id = data.get('binder_id')

    user_card = UserCard.query.filter_by(
        user_id=current_user.id,
        card_id=card.id,
        binder_id=binder_id
    ).first()

    if user_card:
        user_card.quantity += 1
    else:
        user_card = UserCard(
            user_id=current_user.id,
            card_id=card.id,
            binder_id=binder_id
        )
        db.session.add(user_card)

    db.session.commit()

    # Update stats and check achievements
    current_user.update_stats()
    rank_up = check_achievements(current_user, old_total)
    new_rank = current_user.get_rank()

    return jsonify({
        'success': True,
        'message': 'Card added to binder',
        'total_cards': current_user.total_cards,
        'rank': new_rank,
        'rank_up': rank_up
    })


@app.route('/api/binder/remove/<int:user_card_id>', methods=['DELETE'])
@login_required
def api_remove_from_binder(user_card_id):
    """Remove card from binder API."""
    user_card = UserCard.query.filter_by(id=user_card_id, user_id=current_user.id).first()

    if not user_card:
        return jsonify({'success': False, 'error': 'Card not found'})

    db.session.delete(user_card)
    db.session.commit()
    current_user.update_stats()

    return jsonify({'success': True, 'message': 'Card removed'})


@app.route('/api/binder/quantity/<int:user_card_id>', methods=['PATCH'])
@login_required
def api_update_quantity(user_card_id):
    """Update card quantity API."""
    data = request.get_json()
    delta = data.get('delta', 0)

    user_card = UserCard.query.filter_by(id=user_card_id, user_id=current_user.id).first()

    if not user_card:
        return jsonify({'success': False, 'error': 'Card not found'})

    user_card.quantity += delta

    if user_card.quantity <= 0:
        db.session.delete(user_card)

    db.session.commit()
    current_user.update_stats()

    return jsonify({'success': True, 'quantity': max(0, user_card.quantity if user_card.quantity > 0 else 0)})


@app.route('/api/binder/move/<int:user_card_id>', methods=['PATCH'])
@login_required
def api_move_card(user_card_id):
    """Move card to different binder API."""
    data = request.get_json()
    new_binder_id = data.get('binder_id')

    user_card = UserCard.query.filter_by(id=user_card_id, user_id=current_user.id).first()

    if not user_card:
        return jsonify({'success': False, 'error': 'Card not found'})

    if new_binder_id:
        binder = Binder.query.filter_by(id=new_binder_id, user_id=current_user.id).first()
        if not binder:
            return jsonify({'success': False, 'error': 'Binder not found'})

    user_card.binder_id = new_binder_id
    db.session.commit()

    return jsonify({'success': True, 'message': 'Card moved'})


@app.route('/api/binder/<int:binder_id>', methods=['DELETE'])
@login_required
def api_delete_binder(binder_id):
    """Delete binder API."""
    binder = Binder.query.filter_by(id=binder_id, user_id=current_user.id).first()

    if not binder:
        return jsonify({'success': False, 'error': 'Binder not found'})

    UserCard.query.filter_by(binder_id=binder_id).update({'binder_id': None})

    db.session.delete(binder)
    db.session.commit()

    return jsonify({'success': True, 'message': 'Binder deleted'})


@app.route('/api/binder/export')
@login_required
def api_export_collection():
    """Export collection data API."""
    user_cards = UserCard.query.filter_by(user_id=current_user.id).all()

    cards_data = []
    for uc in user_cards:
        card = uc.card
        cards_data.append({
            'name': card.name,
            'set_name': card.set_name,
            'number': card.number,
            'rarity': card.rarity,
            'hp': card.hp,
            'types': card.types,
            'price_market': card.price_market,
            'quantity': uc.quantity
        })

    return jsonify({'success': True, 'cards': cards_data})


@app.route('/api/profile/stats')
@login_required
def api_profile_stats():
    """Get current user stats API."""
    rank = current_user.get_rank()
    next_rank = current_user.get_next_rank()

    return jsonify({
        'success': True,
        'total_cards': current_user.total_cards,
        'unique_pokemon': current_user.unique_pokemon,
        'collection_value': current_user.collection_value,
        'rank': rank,
        'next_rank': next_rank,
        'rank_progress': current_user.get_rank_progress()
    })


# ============== Helper Functions ==============

def get_or_create_card(api_card_id):
    """Get card from database or create if not exists."""
    card = Card.query.filter_by(card_id=api_card_id).first()

    if not card:
        raw_card = card_lookup.get_card_by_id(api_card_id)

        if not raw_card:
            return None

        formatted = card_lookup.format_card_data(raw_card)

        # Get national dex number if available
        national_dex = None
        if raw_card.get('nationalPokedexNumbers'):
            national_dex = raw_card['nationalPokedexNumbers'][0]

        card = Card(
            card_id=formatted['id'],
            name=formatted['name'],
            set_name=formatted['set']['name'],
            set_id=formatted['set']['id'],
            number=formatted['number'],
            rarity=formatted.get('rarity'),
            hp=int(formatted['hp']) if formatted.get('hp') and formatted['hp'].isdigit() else None,
            types=json.dumps(formatted.get('types', [])),
            artist=formatted.get('artist'),
            image_small=formatted['images']['small'],
            image_large=formatted['images']['large'],
            price_market=formatted['prices'].get('market'),
            price_low=formatted['prices'].get('low'),
            price_mid=formatted['prices'].get('mid'),
            price_high=formatted['prices'].get('high'),
            national_dex=national_dex
        )

        db.session.add(card)
        db.session.commit()

    return card


def check_achievements(user, old_total):
    """Check and award achievements after card additions."""
    rank_up = False
    new_total = user.total_cards

    # Check for rank up
    old_rank = None
    new_rank = user.get_rank()

    for rank in RANKS:
        if old_total >= rank['min_cards']:
            old_rank = rank

    if old_rank and new_rank['name'] != old_rank['name']:
        rank_up = True
        achievement = Achievement(
            user_id=user.id,
            achievement_type='rank_up',
            achievement_name=f"Ranked up to {new_rank['name']}!",
            details=json.dumps({'rank': new_rank['name'], 'icon': new_rank['icon']})
        )
        db.session.add(achievement)

    # Check for milestones
    milestones = [10, 50, 100, 250, 500, 1000, 2500, 5000]
    for milestone in milestones:
        if old_total < milestone <= new_total:
            achievement = Achievement(
                user_id=user.id,
                achievement_type='milestone',
                achievement_name=f"Collected {milestone} cards!",
                details=json.dumps({'milestone': milestone})
            )
            db.session.add(achievement)

    # Check for regional dex completion
    regional_progress = user.get_regional_progress()
    for region_id, progress in regional_progress.items():
        if progress['completed']:
            # Check if already has this achievement
            existing = Achievement.query.filter_by(
                user_id=user.id,
                achievement_type='dex_complete',
                achievement_name=f"Completed {progress['name']} Pokédex!"
            ).first()

            if not existing:
                achievement = Achievement(
                    user_id=user.id,
                    achievement_type='dex_complete',
                    achievement_name=f"Completed {progress['name']} Pokédex!",
                    details=json.dumps({'region': region_id})
                )
                db.session.add(achievement)

    db.session.commit()
    return rank_up


# ============== Run Application ==============

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
