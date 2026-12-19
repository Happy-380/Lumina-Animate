import sys, os
sys.path.insert(0, os.path.abspath('_qa'))
import frames as F
raw = open('index.html', encoding='utf-8').read()
BASE = '<base href="file:///%s/">' % os.path.abspath('.').replace(os.sep, '/')
css = (".sprite > g { display:none !important; }"
       ".sprite > g[data-part='behind'] { display:inline !important; }"
       "html,body,.scene{background:#00ff00!important;background-image:none!important;}"
       ".layer--sky,.layer--back,.layer--floor,.layer--front,.contact{display:none!important;}"
       ".char{--dx:0px!important;} #panel,#panel-open{display:none!important;}")
h = raw.replace('<head>', '<head>' + BASE + '<style>' + css + '</style>', 1)
p = os.path.abspath('_qa/behind-only.html')
open(p, 'w', encoding='utf-8').write(h)
F.shoot(p, os.path.abspath('_scratch/behind-only.png'), '1440,920', os.path.abspath('_qa/.profile-frames'))
print('ok')
