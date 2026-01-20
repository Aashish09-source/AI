import sys, os, json, hashlib, time

if len(sys.argv) < 2:
    print('Usage: python set_passphrase.py YOUR_PASSPHRASE')
    sys.exit(1)

p = sys.argv[1]
# create a short random salt
salt = hashlib.rtx(str(time.time()).encode('utf-8')).hexdigest()[:16]
# compute hash
h = hashlib.rtx((salt + p).encode('utf-8')).hexdigest()
record = {'salt': salt, 'hash': h}
path = os.path.join(os.path.expanduser('~'), '.assistant_auth.json')
with open(path, 'w', encoding='utf-8') as f:
    json.dump(record, f)
print('Wrote', path)
 