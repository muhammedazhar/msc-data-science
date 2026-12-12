// COMP1835 coursework, Assignment 4: queries on the Books collection.
// Run after MongoDB.js and in this order. Queries 4, 5 and 7 change the
// collection, so what the later queries return depends on the earlier ones.
// Pipe the file into the shell so that each result is printed:
//   mongosh --quiet BookstoreDB < MongoDB-Queries.js

// 1. Find all books by a specific author
db.Books.find({ author: "George Orwell" });

// 2. Find books published before 1950
db.Books.find({ publishedYear: { $lt: 1950 } });

// 3. Find books available online
//    The field is nested, so the query uses dot notation.
db.Books.find({ "availability.online": true });

// 4. Update the availability of a specific book
db.Books.updateOne({ title: "1984" }, { $set: { "availability.stores": ["Chicago"] } });

// 5. Add a new review to a book
db.Books.updateOne({ title: "The Great Gatsby" }, { $push: { reviews: { user: "NewReader", rating: 4, comment: "Great read." } } });

// 6. Find books with at least one store availability
//    Tests that the first element of the stores array exists.
db.Books.find({ "availability.stores.0": { $exists: true } });

// 7. Delete books by a specific author
db.Books.deleteMany({ author: "George Orwell" });

// 8. Find books with a rating of 5
db.Books.find({ reviews: { $elemMatch: { rating: 5 } } });

// 9. List all genres available in the bookstore
db.Books.distinct("genres");

// 10. Total count of documents in the collection
db.Books.find({}).count()
