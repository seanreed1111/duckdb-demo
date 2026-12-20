COPY authors FROM 'export/authors.csv' (FORMAT 'csv', allow_quoted_nulls false, force_not_null 'name', quote '"', delimiter ',', header 1);
COPY books FROM 'export/books.csv' (FORMAT 'csv', allow_quoted_nulls false, force_not_null ('title', 'author', 'price', 'id'), quote '"', delimiter ',', header 1);
