source tools/env.sh
cd "$D"
if ! test -e kenlm.tar.gz; then
 curl -fsSL https://files.pythonhosted.org/packages/source/k/kenlm/kenlm-0.3.0.tar.gz -o kenlm.tar.gz
fi
echo "c4628bb9fb63c8a6f9240035b8b037385cfc404cb72e933cf48878291edac1e8  kenlm.tar.gz" | sha256sum -c -
tar -xf kenlm.tar.gz
ln -sf "$S/bundle/tools/kenlm/corpus_3gram.binary" models/lm.bin
