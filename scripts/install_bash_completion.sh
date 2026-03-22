#!/bin/bash
# Bash Completion Installation Script for qc-paradox-scanner
# Usage: ./install_bash_completion.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
COMPLETION_SOURCE="$PROJECT_ROOT/scripts/bash_completion.sh"
COMPLETION_TARGET="$HOME/.bash_completion.d/qc-paradox-scanner"

echo "Installing bash completion for qc-paradox-scanner..."

# Create the bash completion directory if it doesn't exist
mkdir -p "$HOME/.bash_completion.d"

# Check if the completion script exists
if [ ! -f "$COMPLETION_SOURCE" ]; then
    echo "Error: Completion script not found at $COMPLETION_SOURCE"
    echo "Please run 'python -m src.main --install-completion bash' to generate it first."
    exit 1
fi

# Copy the completion script
cp "$COMPLETION_SOURCE" "$COMPLETION_TARGET"
chmod +x "$COMPLETION_TARGET"

# Try to source it from bashrc
BASHRC="$HOME/.bashrc"
COMPLETION_LINE="[ -f \"$HOME/.bash_completion.d/qc-paradox-scanner\" ] && source \"$HOME/.bash_completion.d/qc-paradox-scanner\""

if ! grep -q "$COMPLETION_TARGET" "$BASHRC" 2>/dev/null; then
    echo "" >> "$BASHRC"
    echo "# qc-paradox-scanner bash completion" >> "$BASHRC"
    echo "$COMPLETION_LINE" >> "$BASHRC"
    echo "Added completion to ~/.bashrc"
else
    echo "Completion already configured in ~/.bashrc"
fi

echo "Bash completion installed successfully!"
echo "Please run 'source ~/.bashrc' or restart your terminal to enable it."
