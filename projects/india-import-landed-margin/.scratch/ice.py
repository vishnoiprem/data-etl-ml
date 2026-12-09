import subprocess,json,time,sys
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
def curl(u):
    return subprocess.run(['curl','-s','--max-time','50','-H','User-Agent: '+UA,
      '-H','Referer: https://www.icegate.gov.in/Webappl/cdc_duty_details.jsp','-b','cj5.txt','-c','cj5.txt',u],
      capture_output=True,text=True).stdout
def sess():
    subprocess.run(['curl','-s','--max-time','40','-H','User-Agent: '+UA,'-c','cj5.txt','-b','cj5.txt',
      'https://www.icegate.gov.in/Webappl/Trade-Guide-on-Imports'],capture_output=True)
def jget(u,tries=4):
    for _ in range(tries):
        try:
            j=json.loads(curl(u))
            if j: return j
        except: pass
        time.sleep(1.2)
    return None
def duty(cth,ctry='CN'):
    sess()
    j=jget(f'https://www.icegate.gov.in/Webappl/DueFee111?cth_val={cth}&cntrycd={ctry}')
    if not j: return {'ERROR':'no data'}
    return {'BCD':j.get('bcd_rate'),'SWS':j.get('scd_rate'),'AIDC':j.get('aidc_rate'),
            'IGST':j.get('igst_rate'),'cess':j.get('cess_rate'),'chess':j.get('chess_rate'),
            'adc':j.get('adc_rate'),'safg':j.get('safg_rate'),'hlth':j.get('hlth_rate'),
            'bcd_notn':j.get('bcd_notn'),'igst_notn':j.get('igst_notn')}
def desc(cth):
    sess()
    j=jget(f'https://www.icegate.gov.in/Webappl/Desc_details?cth={cth}&item_desc=')
    if not j: return []
    return [(r.get('itc_code'),r.get('itc_desc','')) for r in j.get('rsAllCth',[])]
if __name__=='__main__':
    for c in sys.argv[1:]:
        d=duty(c); print(c,'->',json.dumps(d))
