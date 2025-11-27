from flask import Flask, request, jsonify, abort
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///library.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    borrowed_books = db.relationship('Borrow', backref='user', cascade="all, delete-orphan")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "email": self.email}

class Author(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    books = db.relationship('Book', backref='author', cascade="all, delete-orphan")

    def to_dict(self):
        return {"id": self.id, "name": self.name}

class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(250), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey('author.id'), nullable=False)
    borrows = db.relationship('Borrow', backref='book', cascade="all, delete-orphan")

    def to_dict(self):
        return {"id": self.id, "title": self.title, "author_id": self.author_id, "author_name": self.author.name if self.author else None}

class Borrow(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    borrow_date = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "book_id": self.book_id,
            "borrow_date": self.borrow_date.isoformat()
        }

# Create DB tables
with app.app_context():
    db.create_all()

# ---- User CRUD ----
@app.route('/users', methods=['POST'])
def create_user():
    data = request.get_json()
    if not data or not data.get('name') or not data.get('email'):
        return jsonify({"error":"name and email required"}), 400
    if User.query.filter_by(email=data['email']).first():
        return jsonify({"error":"email already exists"}), 400
    user = User(name=data['name'], email=data['email'])
    db.session.add(user)
    db.session.commit()
    return jsonify(user.to_dict()), 201

@app.route('/users', methods=['GET'])
def get_users():
    users = User.query.all()
    return jsonify([u.to_dict() for u in users])

@app.route('/users/<int:user_id>', methods=['GET'])
def get_user(user_id):
    user = User.query.get_or_404(user_id)
    return jsonify(user.to_dict())

@app.route('/users/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    user = User.query.get_or_404(user_id)
    data = request.get_json()
    if data.get('name'):
        user.name = data['name']
    if data.get('email'):
        # check unique
        exists = User.query.filter(User.email == data['email'], User.id != user_id).first()
        if exists:
            return jsonify({"error":"email already used"}), 400
        user.email = data['email']
    db.session.commit()
    return jsonify(user.to_dict())

@app.route('/users/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return jsonify({"message":"user deleted"}), 200

#Author
@app.route('/authors', methods=['POST'])
def create_author():
    data = request.get_json()
    if not data or not data.get('name'):
        return jsonify({"error":"name required"}), 400
    author = Author(name=data['name'])
    db.session.add(author)
    db.session.commit()
    return jsonify(author.to_dict()), 201

@app.route('/authors', methods=['GET'])
def get_authors():
    authors = Author.query.all()
    return jsonify([a.to_dict() for a in authors])

@app.route('/authors/<int:author_id>/books', methods=['GET'])
def get_author_books(author_id):
    author = Author.query.get_or_404(author_id)
    books = [b.to_dict() for b in author.books]
    return jsonify({"author": author.to_dict(), "books": books})

# ---- Book CRUD ----
@app.route('/books', methods=['POST'])
def create_book():
    data = request.get_json()
    if not data or not data.get('title') or not data.get('author_id'):
        return jsonify({"error":"title and author_id required"}), 400
    if not Author.query.get(data['author_id']):
        return jsonify({"error":"author not found"}), 404
    book = Book(title=data['title'], author_id=data['author_id'])
    db.session.add(book)
    db.session.commit()
    return jsonify(book.to_dict()), 201

@app.route('/books', methods=['GET'])
def get_books():
    author_id = request.args.get('author_id')
    if author_id:
        books = Book.query.filter_by(author_id=author_id).all()
    else:
        books = Book.query.all()
    return jsonify([b.to_dict() for b in books])

@app.route('/books/<int:book_id>', methods=['DELETE'])
def delete_book(book_id):
    book = Book.query.get_or_404(book_id)
    db.session.delete(book)
    db.session.commit()
    return jsonify({"message":"book deleted"}), 200

#Borrow
@app.route('/borrows', methods=['POST'])
def borrow_book():
    data = request.get_json()
    if not data or not data.get('user_id') or not data.get('book_id'):
        return jsonify({"error":"user_id and book_id required"}), 400
    user = User.query.get(data['user_id'])
    book = Book.query.get(data['book_id'])
    if not user or not book:
        return jsonify({"error":"user or book not found"}), 404
    # create borrow record
    borrow = Borrow(user_id=user.id, book_id=book.id)
    db.session.add(borrow)
    db.session.commit()
    return jsonify(borrow.to_dict()), 201

@app.route('/users/<int:user_id>/borrows', methods=['GET'])
def get_user_borrows(user_id):
    user = User.query.get_or_404(user_id)
    borrows = Borrow.query.filter_by(user_id=user.id).all()
    result = []
    for b in borrows:
        d = b.to_dict()
        d['book_title'] = b.book.title if b.book else None
        result.append(d)
    return jsonify(result)

@app.route('/books/<int:book_id>/borrowers', methods=['GET'])
def get_book_borrowers(book_id):
    book = Book.query.get_or_404(book_id)
    borrows = Borrow.query.filter_by(book_id=book.id).all()
    users = []
    for b in borrows:
        if b.user:
            users.append(b.user.to_dict())
    return jsonify({"book": book.to_dict(), "borrowers": users})

#Root
@app.route('/')
def index():
    return jsonify({"message":"Library API is running"})

if __name__ == '__main__':
    app.run(debug=True)
