CREATE TABLE authors("name" VARCHAR PRIMARY KEY, country VARCHAR);
CREATE TABLE books(id INTEGER PRIMARY KEY, title VARCHAR NOT NULL, author VARCHAR NOT NULL, "year" INTEGER, price DECIMAL(6,2) NOT NULL, FOREIGN KEY (author) REFERENCES authors("name"));
CREATE VIEW books_with_country AS SELECT b.id, b.title, b.author, a.country, b."year", b.price FROM (books AS b INNER JOIN authors AS a ON ((a."name" = b.author)));

