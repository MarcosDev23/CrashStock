# CrashStock (v0.1)

Sistema leve de controle de estoque com histórico de movimentações, dashboard e QR Code.
Projetado para uso interno (almoxarifado/ti/manutenção) e pequenos negócios que precisam de um fluxo simples e rápido.

---

## ✅ Principais recursos

- **Produtos**
  - Cadastro com: nome, código, estoque, mínimo, localização e imagem
  - Busca por nome ou código
  - Status de estoque (OK / Crítico)

- **Movimentações**
  - Entrada e Saída com observação (obs.)
  - Histórico filtrável por período e produto
  - Registro de usuário responsável

- **Dashboard**
  - KPIs (produtos, críticos, entradas, saídas)
  - Gráfico por período com filtros

- **QR Code**
  - QR por produto
  - Leitura no celular abre uma **página pública minimalista** (sem acesso ao sistema)
  - Página pública mostra apenas:
    - **Código**
    - **Imagem**
    - **Estoque**
    - **Localização**

- **Usuários**
  - Gestão de usuários
  - Perfil admin

---

## 🖼️ Screenshots

### Início

<img src="docs/images/Inicio.png" width="900" />

### Dashboard

<img src="docs/images/Dashboard.png" width="900" />

### Produtos

<img src="docs/images/Produtos.png" width="900" />

### Histórico

<img src="docs/images/Historico.png" width="900" />

### Usuários

<img src="docs/images/Usuarios.png" width="900" />

---

## 🧱 Stack

- Python + Flask
- Flask-Login (autenticação)
- Flask-SQLAlchemy + SQLite
- Templates Jinja2 + HTML/CSS
- QR Code (qrcode)

---

## ⚙️ Instalação (modo desenvolvimento)

Clone o repositório e instale dependências:

```bash
git clone https://github.com/MarcosDev23/CrashStock.git
cd CrashStock

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```


Para rodar na rede local:

flask --app wsgi run --debug --host 0.0.0.0 --port 5000


Criar usuário admin

flask --app wsgi create-admin


🗺️ Roadmap (ideias)

Inventário por contagem (com QR no celular)

Exportação CSV/PDF

Arquivamento de produtos (sem apagar histórico)

Backup/restore guiado do SQLite

Paginação e filtros avançados
