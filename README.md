# Ollama Model Remover

Terminal UI for removing local Ollama models with keyboard selection.

It loads models from `ollama list`, lets you mark models with Space, and removes selected models with `ollama rm` after a confirmation prompt.

## Features

- Arrow-key navigation
- Space toggles models from `[ ]` to `[*]`
- Enter deletes all selected models
- Confirmation before deletion by default
- Reload model list without restarting
- No Python dependencies outside the standard library

## Requirements

- Python 3.10+
- Ollama installed and available as `ollama`
- A running Ollama daemon

## Usage

```bash
python3 ollama_model_remover.py
```

Or make it executable:

```bash
chmod +x ollama_model_remover.py
./ollama_model_remover.py
```

## Controls

| Key | Action |
| --- | --- |
| Up / Down | Move cursor |
| Space | Mark or unmark the current model |
| Enter | Delete selected models |
| `a` | Select or unselect all models |
| `r` | Reload models from Ollama |
| `q` / Esc | Quit |

## Skip Confirmation

```bash
python3 ollama_model_remover.py --no-confirm
```

Use this carefully. Selected models are removed immediately when Enter is pressed.

## License

MIT

