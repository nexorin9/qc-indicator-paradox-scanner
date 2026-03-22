#!/bin/bash
# Zsh Completion Installation Script for qc-paradox-scanner
# Usage: ./install_zsh_completion.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
COMPLETION_SOURCE="$PROJECT_ROOT/scripts/_qc_paradox_scanner"
COMPLETION_TARGET="$HOME/.zsh/completions/_qc_paradox_scanner"

echo "Installing zsh completion for qc-paradox-scanner..."

# Create the zsh completions directory if it doesn't exist
mkdir -p "$HOME/.zsh/completions"

# Check if the completion script exists
if [ ! -f "$COMPLETION_SOURCE" ]; then
    echo "Error: Completion script not found at $COMPLETION_SOURCE"
    echo "Please run 'python -m src.main --install-completion zsh' to generate it first."
    exit 1
fi

# Copy the completion script
cp "$COMPLETION_SOURCE" "$COMPLETION_TARGET"
chmod +x "$COMPLETION_TARGET"

# Add to fpath if not already present
ZSHRC="$HOME/.zshrc"
FPATH_LINE="fpath=(~/.zsh/completions \$fpath)"

if ! grep -q "\.zsh/completions" "$ZSHRC" 2>/dev/null; then
    echo "" >> "$ZSHRC"
    echo "# qc-paradox-scanner zsh completion" >> "$ZSHRC"
    echo "$FPATH_LINE" >> "$ZSHRC"
    echo "Added completions to fpath in ~/.zshrc"
    echo "Running 'autoload -Uz compinit' to refresh completions..."
    echo "compinit" >> "$ZSHRC"
else
    echo "Completions directory already in fpath"
fi

echo "Zsh completion installed successfully!"
echo "Please run 'source ~/.zshrc' or restart your terminal to enable it."
