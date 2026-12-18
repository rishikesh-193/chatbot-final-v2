-- Migration 0002: Extracted lead paragraphs and verified image metadata
ALTER TABLE articles ADD COLUMN lead_paragraphs_json TEXT;
ALTER TABLE articles ADD COLUMN image_width INTEGER;
ALTER TABLE articles ADD COLUMN image_height INTEGER;
ALTER TABLE articles ADD COLUMN image_source TEXT;
