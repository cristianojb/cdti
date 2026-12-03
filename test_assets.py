import unittest,threading,http.client
from http.server import ThreadingHTTPServer
from app import Handler
class AssetsTest(unittest.TestCase):
 def test_static_files_are_fresh_and_support_versions(self):
  server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
  thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
  try:
   conn=http.client.HTTPConnection('127.0.0.1',server.server_port)
   conn.request('GET','/app.js?v=cancelled-status');response=conn.getresponse();body=response.read().decode()
   self.assertEqual(response.status,200);self.assertIn('no-store',response.getheader('Cache-Control',''));self.assertIn('Reserva desfeita',body)
   conn.request('GET','/');response=conn.getresponse();body=response.read().decode();self.assertIn('no-store',response.getheader('Cache-Control',''));self.assertIn('/app.js?v=',body);conn.close()
  finally:server.shutdown();server.server_close();thread.join()
if __name__=='__main__':unittest.main()
