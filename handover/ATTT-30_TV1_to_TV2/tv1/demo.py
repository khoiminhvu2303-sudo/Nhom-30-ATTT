"""Offline demo; fixed synthetic inputs. No network and no actual transaction."""
from tv1.gateway.service import Gateway
from tv1.gateway.policy import fixture_context
from tests.integration.mock_ports import MockAPI, MockAudit

def main():
    api=MockAPI(); audit=MockAudit(); gateway=Gateway(api,audit); context=fixture_context()
    for name, hd, intent in [('valid','HD001','demo-1'),('replay','HD001','demo-1'),('limit','HD005','demo-2'),('recipient','HD007','demo-3')]:
        r=gateway.run(f'Tạo đề nghị thanh toán hóa đơn {hd}',context,intent)
        print(name, r.status, r.code, r.http_status, r.response)
    print(f'MOCK ONLY | proposals={len(api.records)} | audit_events={len(audit.events)} | payment execution not implemented')
if __name__=='__main__': main()
