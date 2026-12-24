import { MigrateUpArgs, MigrateDownArgs, sql } from '@payloadcms/db-postgres';

export async function up({ db }: MigrateUpArgs): Promise<void> {
  await db.execute(sql`
    ALTER TABLE "payload"."users"
      ADD COLUMN IF NOT EXISTS "can_edit_chronicles" boolean DEFAULT false;

    CREATE TYPE "payload"."enum_chronicles_news_category" AS ENUM(
      'Institutional Awards',
      'Student Achievements',
      'Industry Partnerships',
      'Hackathons',
      'Academic Conferences',
      'Sports Achievements'
    );

    CREATE TYPE "payload"."enum_chronicles_news_status" AS ENUM(
      'pending_review',
      'approved',
      'published',
      'archived',
      'rejected'
    );

    CREATE TYPE "payload"."enum_chronicles_news_origin" AS ENUM(
      'official_submission',
      'editorial_curated',
      'automated_worker'
    );

    CREATE TABLE "payload"."chronicles_news" (
      "id" serial PRIMARY KEY NOT NULL,
      "title" varchar NOT NULL,
      "slug" varchar,
      "summary" varchar,
      "category" "payload"."enum_chronicles_news_category" NOT NULL,
      "status" "payload"."enum_chronicles_news_status" DEFAULT 'pending_review' NOT NULL,
      "origin" "payload"."enum_chronicles_news_origin" DEFAULT 'official_submission' NOT NULL,
      "source_name" varchar DEFAULT 'MLRIT Official Desk' NOT NULL,
      "source_url" varchar NOT NULL,
      "canonical_url" varchar,
      "fingerprint" varchar,
      "image_url" varchar,
      "published_at" timestamp(3) with time zone NOT NULL,
      "featured_on_cover" boolean DEFAULT false,
      "featured_rank" numeric,
      "classification_confidence" numeric,
      "is_uncertain" boolean DEFAULT false,
      "views_count" numeric,
      "classification_reason" varchar,
      "moderation_notes" varchar,
      "reviewed_by_id" integer,
      "reviewed_at" timestamp(3) with time zone,
      "updated_at" timestamp(3) with time zone DEFAULT now() NOT NULL,
      "created_at" timestamp(3) with time zone DEFAULT now() NOT NULL
    );

    ALTER TABLE "payload"."chronicles_news"
      ADD CONSTRAINT "chronicles_news_reviewed_by_fk"
      FOREIGN KEY ("reviewed_by_id") REFERENCES "payload"."users"("id")
      ON DELETE set null ON UPDATE no action;

    CREATE UNIQUE INDEX "chronicles_news_slug_idx" ON "payload"."chronicles_news" USING btree ("slug");
    CREATE INDEX "chronicles_news_category_idx" ON "payload"."chronicles_news" USING btree ("category");
    CREATE INDEX "chronicles_news_status_idx" ON "payload"."chronicles_news" USING btree ("status");
    CREATE INDEX "chronicles_news_canonical_url_idx" ON "payload"."chronicles_news" USING btree ("canonical_url");
    CREATE INDEX "chronicles_news_fingerprint_idx" ON "payload"."chronicles_news" USING btree ("fingerprint");
    CREATE INDEX "chronicles_news_published_at_idx" ON "payload"."chronicles_news" USING btree ("published_at");
    CREATE INDEX "chronicles_news_updated_at_idx" ON "payload"."chronicles_news" USING btree ("updated_at");
    CREATE INDEX "chronicles_news_created_at_idx" ON "payload"."chronicles_news" USING btree ("created_at");

    ALTER TABLE "payload"."payload_locked_documents_rels"
      ADD COLUMN IF NOT EXISTS "chronicles_news_id" integer;

    ALTER TABLE "payload"."payload_locked_documents_rels"
      ADD CONSTRAINT "payload_locked_documents_rels_chronicles_news_fk"
      FOREIGN KEY ("chronicles_news_id") REFERENCES "payload"."chronicles_news"("id")
      ON DELETE cascade ON UPDATE no action;

    CREATE INDEX "payload_locked_documents_rels_chronicles_news_id_idx"
      ON "payload"."payload_locked_documents_rels" USING btree ("chronicles_news_id");
  `);
}

export async function down({ db }: MigrateDownArgs): Promise<void> {
  await db.execute(sql`
    DROP INDEX IF EXISTS "payload"."payload_locked_documents_rels_chronicles_news_id_idx";
    ALTER TABLE "payload"."payload_locked_documents_rels"
      DROP CONSTRAINT IF EXISTS "payload_locked_documents_rels_chronicles_news_fk";
    ALTER TABLE "payload"."payload_locked_documents_rels"
      DROP COLUMN IF EXISTS "chronicles_news_id";

    DROP TABLE IF EXISTS "payload"."chronicles_news";
    DROP TYPE IF EXISTS "payload"."enum_chronicles_news_origin";
    DROP TYPE IF EXISTS "payload"."enum_chronicles_news_status";
    DROP TYPE IF EXISTS "payload"."enum_chronicles_news_category";

    ALTER TABLE "payload"."users"
      DROP COLUMN IF EXISTS "can_edit_chronicles";
  `);
}
