-- ============================================================
-- Seed: experiencias disponibles de Esotérico MVP
-- Idempotente: se puede ejecutar varias veces sin duplicar filas.
-- Uso: psql "$DATABASE_URL" -f database/seeds/001_experiences.sql
-- ============================================================

INSERT INTO experiences (
    id,
    slug,
    name,
    description,
    price,
    currency,
    input_type,
    ai_provider,
    active,
    created_at
)
VALUES
    (
        gen_random_uuid(),
        'lectura-de-manos',
        'Lectura de Manos',
        'Descubre los mensajes que tus líneas revelan sobre tu camino y potencial.',
        4999.00,
        'ARS',
        'image',
        'gemini',
        true,
        now()
    ),
    (
        gen_random_uuid(),
        'numerologia',
        'Numerología Sagrada',
        'Descubre los números que rigen tu destino y personalidad a través de tu fecha de nacimiento.',
        4499.00,
        'ARS',
        'text',
        'gemini',
        true,
        now()
    )
ON CONFLICT (slug) DO NOTHING;
