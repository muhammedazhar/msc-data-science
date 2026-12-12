-- COMP1835 coursework, Assignment 2: queries on the posts table.
-- Run after Cassandra.cql and in this order. Queries 5, 6, 8, 9 and 11 change
-- the table, so what the later queries return depends on the earlier ones.
--   cqlsh -f Cassandra-Queries.cql

USE blog_platform;

-- 1. Retrieve all columns for 10 posts
SELECT * FROM posts LIMIT 10;

-- 2. Find posts by a specific author
--    The author column is not part of the primary key, so Cassandra needs
--    ALLOW FILTERING and scans the whole table.
SELECT * FROM posts WHERE author = 'Bob Smith' ALLOW FILTERING;

-- 3. Count the number of posts
SELECT COUNT(*) FROM posts;

-- 4. Retrieve posts published after a specific date
SELECT * FROM posts WHERE publish_date > '2024-04-15' ALLOW FILTERING;

-- 5. Update the view count
UPDATE posts SET views = 568 WHERE post_id = 28;

-- 6. Add a new tag to an existing post
UPDATE posts SET tags = tags + {'Education'} WHERE post_id = 11;

-- 7. Retrieve posts with a specific tag
SELECT * FROM posts WHERE tags CONTAINS 'AI' ALLOW FILTERING;

-- 8. Delete a post
DELETE FROM posts WHERE post_id = 18;

-- 9. Modifying the table schema
ALTER TABLE posts ADD comments_count int;

-- 10. Selecting specific posts
--     Posts 41 and 42 do not exist until query 11 has run.
SELECT * FROM posts WHERE post_id IN (41, 42, 3);

-- 11. Batch operations
--     Inserts two posts and deletes a third in one batch.
BEGIN BATCH
    INSERT INTO posts (post_id, title, author, content, tags, publish_date, views, likes) VALUES (41, 'Introduction to Cassandra', 'Tim Yen', 'Content about Cassandra...', {'Cassandra', 'Database'}, '2024-01-01', 100, 20);
    INSERT INTO posts (post_id, title, author, content, tags, publish_date, views, likes) VALUES (42, 'Cassandra vs. SQL Databases', 'Joe Joseph', 'Comparing Cassandra to other databases...', {'Cassandra', 'Comparison'}, '2024-01-02', 150, 30);
    DELETE from posts WHERE post_id = 3;
APPLY BATCH;
