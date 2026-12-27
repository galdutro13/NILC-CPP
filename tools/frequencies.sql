-- Preserve the previous C++ result (last row in ascending ID order).
-- Duplicate records have no evidence of disjoint corpus coverage.
SELECT DISTINCT ON (word COLLATE "C") word, freq
FROM frequencies
ORDER BY word COLLATE "C", id DESC;
