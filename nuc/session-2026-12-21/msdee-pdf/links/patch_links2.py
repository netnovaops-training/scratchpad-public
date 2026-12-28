# 12-22: sites that refuse plain fetchers (403/429: AP, Wikipedia) fall back to the browser print (gotenberg is
# walled off from the home network by pd-sandbox-fw, and /api/text already checked the address).
p = "/home/user/print-dammit/app.py"
s = open(p, encoding="utf-8").read()
a = '''    except ValueError as e:
        raise LinkError(str(e))
    kind = next('''
if "(403)" not in s:
    assert s.count(a) == 1
    s = s.replace(a, '''    except ValueError as e:
        if "(403)" in str(e) or "(429)" in str(e):   # the site blocks fetchers but lets browsers in
            return gotenberg("/forms/chromium/convert/url", fields={**LETTER, "url": url}), {"source": url}
        raise LinkError(str(e))
    kind = next(''')
    open(p, "w", encoding="utf-8").write(s)
print("ok")
