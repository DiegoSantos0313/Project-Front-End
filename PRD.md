# Bella Pizza - PRD

## Original Problem
Site responsivo para pizzaria Bella Pizza com HTML5/CSS3/JS moderno. Adaptado para stack React + FastAPI + MongoDB (a pedido do usuário) mantendo funcionalidades completas.

## Personas
- Cliente casual buscando pedir pizza rápido
- Cliente cadastrado que quer acompanhar pedido e repetir compras
- Admin/dono verificando cardápio

## Core Requirements
1. Home com hero, promoções, populares, combos, bebidas/acompanhamentos, redes sociais
2. Cardápio com filtros por categoria (Tradicionais, Especiais, Doces, Bebidas, Acompanhamentos, Combos)
3. Detalhes do produto (modal): tamanho, borda, adicionais, quantidade, observações
4. Carrinho com subtotal, taxa de entrega, total
5. Cadastro/Login (nome, email, telefone, CPF, senha, endereço) via JWT
6. Área do cliente (dados, pedidos, endereços, sair)
7. Checkout com endereço, pagamento (PIX/Cartão/Dinheiro mock), observações
8. Acompanhamento do pedido em 4 etapas visuais
9. História institucional
10. Contato com formulário
11. Rodapé completo

## Implemented (Feb 2026)
- Backend FastAPI com JWT auth, cardápio seedado, pedidos, contato, endereços
- Admin seed: diegosantosads26@gmail.com
- Frontend React com todas as páginas e componentes
- Simulação automática de status (avança ~1/min)
- Carrinho persistente em localStorage

## Backlog / Next
- P1: Cupons de desconto
- P1: Painel admin para editar cardápio
- P2: Integração real Stripe/PIX
- P2: Notificações push do pedido
