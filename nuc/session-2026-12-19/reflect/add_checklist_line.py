import os
p=os.path.expanduser("~/nuc-homelab/web/public/wall/ivy-beta/index.html")
f=open(p,"r+");s=f.read()
anchor='over-ripe</a> <span class="tag">beta</span></label>\n'
line=('  <label><input type="checkbox" name="add" value="reflect-sky"> Pond mirrors more of the sky: in a lunar eclipse the moon\'s reflection turns copper and dims with it, '
      'and a rainbow\'s legs show faintly in the back of the pond where it reflects open sky (hidden behind the mirrored trees). '
      'Preview: <a href="app/beta.html?time=day&amp;wx=clear&amp;bow=1">rainbow</a>, <a href="app/beta.html?time=night&amp;wx=clear&amp;eclipse=lunar">lunar eclipse</a> <span class="tag">beta</span></label>\n')
if 'value="reflect-sky"' not in s:
    assert s.count(anchor)==1; s=s.replace(anchor,anchor+line)
f.seek(0);f.write(s);f.truncate();f.close();print("ok")
