#!/usr/bin/env bash

# Cores para o terminal (Rich Aesthetics)
GREEN='\033[0;32m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # Sem cor
BOLD='\033[1m'

# Símbolos
CHECK="[${GREEN}✓${NC}]"
INFO="[${BLUE}i${NC}]"
WARN="[${YELLOW}!${NC}]"
ERROR="[${RED}✗${NC}]"

# Diretório do projeto
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR" || exit 1

echo -e "${BLUE}${BOLD}===================================================${NC}"
echo -e "${BLUE}${BOLD}        Monitor de Saúde BLE — Inicializador        ${NC}"
echo -e "${BLUE}${BOLD}===================================================${NC}"

# Parse dos argumentos
AUTO_INSTALL=false
NO_RUN=false

for arg in "$@"; do
    case $arg in
        -y|--yes)
            AUTO_INSTALL=true
            shift
            ;;
        --no-run)
            NO_RUN=true
            shift
            ;;
        *)
            ;;
    esac
done

# 1. Verificar se o python3 está instalado no sistema
if ! command -v python3 &> /dev/null; then
    echo -e "${ERROR} Python 3 não está instalado no sistema. Por favor, instale-o e tente novamente."
    exit 1
fi

# 2. Verificar se o requirements.txt existe
if [ ! -f "requirements.txt" ]; then
    echo -e "${ERROR} Arquivo 'requirements.txt' não encontrado no diretório do projeto."
    exit 1
fi

# 3. Verificar ambiente virtual (venv)
VENV_DIR="venv"
VENV_PYTHON="$VENV_DIR/bin/python"
RECREATE_VENV=false

if [ -d "$VENV_DIR" ]; then
    if [ -f "$VENV_PYTHON" ] && [ -x "$VENV_PYTHON" ]; then
        # Verificar se o venv python funciona
        if ! "$VENV_PYTHON" -c "import sys" &> /dev/null; then
            echo -e "${WARN} O ambiente virtual existente parece estar corrompido ou foi movido."
            RECREATE_VENV=true
        fi
    else
        echo -e "${WARN} Ambiente virtual encontrado, mas o interpretador Python não está acessível."
        RECREATE_VENV=true
    fi
else
    echo -e "${INFO} Ambiente virtual não encontrado."
    RECREATE_VENV=true
fi

if [ "$RECREATE_VENV" = true ]; then
    if [ "$AUTO_INSTALL" = true ]; then
        RESPONSE="y"
    else
        echo -e -n "${YELLOW}Deseja criar um novo ambiente virtual venv? (s/n): ${NC}"
        read -r RESPONSE
    fi

    if [[ "$RESPONSE" =~ ^[SsYy]$ ]] || [ "$RESPONSE" = "" ]; then
        echo -e "${INFO} Criando ambiente virtual em ./$VENV_DIR..."
        if [ -d "$VENV_DIR" ]; then
            rm -rf "$VENV_DIR"
        fi
        python3 -m venv "$VENV_DIR"
        if [ $? -ne 0 ]; then
            echo -e "${ERROR} Erro ao criar o ambiente virtual."
            exit 1
        fi
        echo -e "${CHECK} Ambiente virtual criado com sucesso!"
    else
        echo -e "${ERROR} Execução cancelada pois o ambiente virtual é necessário."
        exit 1
    fi
fi

# 4. Verificar dependências
echo -e "${INFO} Verificando dependências em 'requirements.txt'..."

# Testa se as dependências estão satisfeitas localmente sem bater na internet
"$VENV_PYTHON" -m pip install -r requirements.txt --dry-run --no-index &> /dev/null
DEPS_OK=$?

if [ $DEPS_OK -eq 0 ]; then
    echo -e "${CHECK} Todas as dependências já estão instaladas e atualizadas."
else
    echo -e "${WARN} Algumas dependências estão ausentes ou desatualizadas."
    
    if [ "$AUTO_INSTALL" = true ]; then
        RESPONSE="y"
    else
        echo -e -n "${YELLOW}Deseja instalar as dependências agora? (s/n): ${NC}"
        read -r RESPONSE
    fi

    if [[ "$RESPONSE" =~ ^[SsYy]$ ]] || [ "$RESPONSE" = "" ]; then
        echo -e "${INFO} Instalando dependências (pode levar alguns minutos)..."
        # Usamos o python venv diretamente para evitar problemas de shebang/interpreter
        "$VENV_PYTHON" -m pip install --upgrade pip
        "$VENV_PYTHON" -m pip install -r requirements.txt
        
        if [ $? -eq 0 ]; then
            echo -e "${CHECK} Dependências instaladas com sucesso!"
        else
            echo -e "${ERROR} Ocorreu um erro ao instalar as dependências."
            exit 1
        fi
    else
        echo -e "${ERROR} Não é possível rodar o projeto sem as dependências instaladas."
        exit 1
    fi
fi

# 5. Executar o projeto
if [ "$NO_RUN" = true ]; then
    echo -e "${CHECK} Verificação concluída. O projeto não será iniciado devido à opção --no-run."
    exit 0
fi

echo -e "${GREEN}${BOLD}Iniciando o projeto (main.py)...${NC}"
echo -e "${BLUE}Pressione Ctrl+C para encerrar o servidor.${NC}"
echo -e "${BLUE}===================================================${NC}"
echo ""

# Executa o main.py usando o python do venv
exec "$VENV_PYTHON" main.py
