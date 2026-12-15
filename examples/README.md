# Plugboard examples

This folder contains all of the [step-by-step tutorials](tutorials) and [demos](demos) featured in the [docs](https://docs.plugboard.dev).

The Jupyter notebooks can be run locally, in [Github codespaces](https://codespaces.new/plugboard-dev/plugboard), or in any other hosted Python 3.12+ environment.

Start with the [Simple Model notebook](demos/fundamentals/001_simple_model/simple-model.ipynb).
It reads `input.csv` from the same directory and computes a cumulative sum.
Opening a Colab badge loads the notebook from `main` without its sibling files.

For numbered documentation, use the matching release tag (for example, `v0.9.0`
for version 0.9.0) in place of `main` below. Open the notebook from that checkout
and install both local packages into your kernel environment. From a terminal
in a new working directory, run these commands.

```shell
git clone --branch main https://github.com/plugboard-dev/plugboard.git
cd plugboard
python -m pip install ./plugboard-schemas .
cd examples/demos/fundamentals/001_simple_model
```

Start Jupyter there or use `%cd` inside the kernel to enter the same directory.
Use a fresh checkout to protect existing outputs. For optional integrations
replace `.` in the install command with `".[llm]"` or `".[ray]"` as appropriate.
Skip notebook installs for packages you already installed from source.

<div align="center">

<a href="https://colab.research.google.com/github/plugboard-dev/plugboard/blob/main/examples/demos/fundamentals/001_simple_model/simple-model.ipynb"><img src="https://colab.research.google.com/assets/colab-badge.svg"></a>
[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/plugboard-dev/plugboard)

</div>
