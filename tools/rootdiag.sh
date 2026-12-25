#!/system/bin/sh
{
  echo "=== rootdiag ==="
  id
  cat /proc/self/attr/current
  getenforce
} > /data/local/tmp/rootdiag.txt 2>&1

SUQ=/data/local/tmp/suqueue
mkdir -p "$SUQ"
chmod 0777 "$SUQ"

while true; do
  if [ -f /data/local/tmp/rootcmd.sh ]; then
    mv /data/local/tmp/rootcmd.sh /data/local/tmp/rootcmd.running
    /system/bin/sh /data/local/tmp/rootcmd.running > /data/local/tmp/rootcmd.out 2>&1
    echo "rc=$?" >> /data/local/tmp/rootcmd.out
    mv /data/local/tmp/rootcmd.running /data/local/tmp/rootcmd.done
  fi

  for req in "$SUQ"/*.req; do
    [ -f "$req" ] || continue
    base=${req%.req}
    /system/bin/sh "$req" > "$base.out.tmp" 2>&1
    rc=$?
    chmod 0666 "$base.out.tmp" 2>/dev/null
    mv "$base.out.tmp" "$base.out" 2>/dev/null
    echo "$rc" > "$base.rc.tmp"
    chmod 0666 "$base.rc.tmp" 2>/dev/null
    mv "$base.rc.tmp" "$base.rc" 2>/dev/null
    rm -f "$req" 2>/dev/null
  done

  sleep 0.05
done
