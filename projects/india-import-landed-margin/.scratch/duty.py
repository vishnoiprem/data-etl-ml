import subprocess,json,sys,urllib.parse
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
def curl(url,extra=None):
    cmd=['curl','-s','--max-time','50','-H','User-Agent: '+UA,'-H','Referer: https://www.icegate.gov.in/Webappl/cdc_duty_details.jsp','-b','cj5.txt','-c','cj5.txt']
    if extra: cmd+=extra
    cmd.append(url)
    return subprocess.run(cmd,capture_output=True,text=True).stdout
def duty(cth,country='CN'):
    # refresh session
    subprocess.run(['curl','-s','--max-time','40','-H','User-Agent: '+UA,'-c','cj5.txt','-b','cj5.txt',
      'https://www.icegate.gov.in/Webappl/Trade-Guide-on-Imports'],capture_output=True)
    for attempt in range(4):
        o=curl(f'https://www.icegate.gov.in/Webappl/DueFee1?cth_val={cth}&cntrycd={country}')
        try:
            j=json.loads(o)
            if j: return j
        except: pass
        import time; time.sleep(1.5)
    return {'ERROR':o[:200] if 'o' in dir() else 'empty'}
def desc(cth):
    o=curl(f'https://www.icegate.gov.in/Webappl/Desc_details?cth={cth}&item_desc=')
    try:
        j=json.loads(o); rows=j.get('rsAllCth',[])
        return [(r.get('itc_code'),r.get('itc_desc','')[:70]) for r in rows]
    except: return [('ERR',o[:150])]
if __name__=='__main__':
    mode=sys.argv[1]
    for cth in sys.argv[2:]:
        if mode=='duty':
            d=duty(cth)
            if 'ERROR' in d: print(cth,'ERR',d['ERROR'])
            else:
                print(f"{cth}: BCD={d.get('bcd_rate')}% SWS(scd)={d.get('scd_rate')}% AIDC={d.get('aidc_rate')}% "
                      f"IGST={d.get('igst_rate')}% cess={d.get('cess_rate')}% chess={d.get('chess_rate')}% "
                      f"adc={d.get('adc_rate')}% safg={d.get('safg_rate')}% hlth={d.get('hlth_rate')}% sapta={d.get('sapta_rate')}%")
        else:
            print('##',cth)
            for c,de in desc(cth): print('   ',c,'|',de)
