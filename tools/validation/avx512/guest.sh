#!/bin/bash
set -euo pipefail
mkdir iso
cd iso
cp /usr/lib/ISOLINUX/isolinux.bin /usr/lib/syslinux/modules/bios/ldlinux.c32 .
cp /vm/guest/boot/vmlinuz* vmlinuz
python /setup/image.py
gzip -1 -n init.cpio;mv init.cpio.gz init.gz
cat > isolinux.cfg <<'EOF'
serial 0 115200
default test
prompt 0
timeout 1
label test
  kernel vmlinuz
  append initrd=init.gz console=ttyS0,115200 earlyprintk=serial,ttyS0,115200 random.trust_cpu=on nokaslr nosmp rdinit=/init
EOF
cd ..
genisoimage -o tests.iso -R -quiet -b isolinux.bin -c boot.cat -no-emul-boot -boot-load-size 4 -boot-info-table iso
cat > bx <<'EOF'
memory: guest=384,host=384
romimage: file=/usr/share/bochs/BIOS-bochs-latest
vgaromimage: file=/usr/share/bochs/VGABIOS-lgpl-latest
cpu: model=corei7_icelake_u, count=1, ips=30000000
clock: sync=none, time0=local
display_library: rfb, options="timeout=0"
mouse: enabled=0
boot: cdrom
ata0-master: type=cdrom,path=tests.iso,status=inserted
com1: enabled=1,mode=file,dev=/out/console.log
log: /out/bochs.log
error: action=report
info: action=report
panic: action=fatal
debug: action=ignore
EOF
echo c >go
cp bx /out/config
bochs-bin -q -f bx -rc go </dev/null >/out/debug.log 2>&1 &
pid=$!
trap 'kill -TERM "$pid" 2>/dev/null || true' EXIT
while kill -0 "$pid" 2>/dev/null;do
 if [[ -f /out/console.log ]]; then
   if grep -aFq 'NILC END' /out/console.log; then break; fi
   if grep -aFq 'Kernel panic' /out/console.log;then tail -10 /out/console.log;exit 8;fi
 fi
 sleep 3
done
tail -8 /out/bochs.log || true
tail -8 /out/debug.log || true
grep -aE '^NILC|^START |^RESULT |^multiple ' /out/console.log || true
grep -aq 'NILC END failures=0' /out/console.log
