-- ============================================================
-- Dados iniciais — ajuste os valores antes de executar
-- ============================================================

INSERT INTO config_negocio (chave, valor, descricao) VALUES
    ('nome_negocio',       'Salgaderia',           'Nome do negócio exibido pelo agente'),
    ('nome_agente',        'Mari',                 'Nome do agente virtual'),
    ('horario_abertura',   '10',                   'Hora de abertura (0-23)'),
    ('horario_fechamento', '23',                   'Hora de fechamento (0-23)'),
    ('antecedencia_horas', '24',                   'Horas mínimas de antecedência para pedido'),
    ('minimo_unidades',    '25',                   'Quantidade mínima por pedido'),
    ('incremento',         '25',                   'Múltiplo de unidades aceito (25, 50, 75, 100...)'),
    ('dono_whatsapp',      '5519XXXXXXXXX',        'Número do dono para handoff (com código do país)'),

    -- ⚠️ SUBSTITUA OS PREÇOS ABAIXO ANTES DE USAR
    ('preco_coxinha',      '0.00',                 'Preço por cento de coxinha'),
    ('preco_bolinha',      '0.00',                 'Preço por cento de bolinha de queijo'),
    ('preco_croquete',     '0.00',                 'Preço por cento de croquete'),
    ('preco_presunto',     '0.00',                 'Preço por cento de presunto e queijo'),

    ('pix_chave',          'SEU_PIX_AQUI',         'Chave Pix para pagamento'),
    ('endereco',           'ENDEREÇO DA SALGADERIA', 'Endereço para retirada'),
    ('instagram',          '',                     'Instagram (opcional)'),
    ('observacoes',        'Salgados vendidos já fritos. Apenas retirada no local.', 'Info extra')

ON CONFLICT (chave) DO UPDATE SET valor = EXCLUDED.valor;
