"""Serve one Windows webcam to a local MJPEG reader."""

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import sys
from time import monotonic, sleep

import cv2


STREAM_WIDTH = 640


class MjpegHandler(BaseHTTPRequestHandler):
    """Encode and send camera frames for the active local client."""

    def do_GET(self):
        if self.path != '/stream.mjpg':
            self.send_error(404)
            return

        self.connection.settimeout(3)
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
            self.end_headers()
            while True:
                started = monotonic()
                ok, frame = self.server.camera.read()
                if not ok or frame is None:
                    print('Could not read a webcam frame', file=sys.stderr, flush=True)
                    return
                height, width = frame.shape[:2]
                if width > STREAM_WIDTH:
                    size = (STREAM_WIDTH, round(height * STREAM_WIDTH / width))
                    frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
                ok, jpeg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                if not ok:
                    print('Could not encode a webcam frame', file=sys.stderr, flush=True)
                    return

                payload = jpeg.tobytes()
                header = (
                    '--frame\r\nContent-Type: image/jpeg\r\n'
                    f'Content-Length: {len(payload)}\r\n\r\n'
                )
                self.wfile.write(header.encode('ascii') + payload + b'\r\n')
                sleep(max(0.0, 1 / 20 - (monotonic() - started)))
        except (ConnectionError, TimeoutError):
            return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--camera', type=int, default=0, help='Windows camera index')
    parser.add_argument('--port', type=int, default=8090, help='Local HTTP port')
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('--port must be between 0 and 65535')

    camera = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    try:
        if not camera.isOpened():
            print(f'Could not open Windows camera {args.camera}', file=sys.stderr)
            return 1
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, STREAM_WIDTH)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        with HTTPServer(('127.0.0.1', args.port), MjpegHandler) as server:
            server.camera = camera
            print(f'Windows webcam at http://127.0.0.1:{server.server_port}/stream.mjpg', flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except OSError as error:
        print(f'Webcam server: {error}', file=sys.stderr)
        return 1
    finally:
        camera.release()


if __name__ == '__main__':
    sys.exit(main())
