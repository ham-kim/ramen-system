#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from std_msgs.msg import Float32
import serial
class LoadcellBridge(Node):
    def __init__(self):
        super().__init__('loadcell_bridge')
        # 파라미터(필요하면 launch에서 바꿀 수 있게 해두는 용도)
        self.declare_parameter('port', '/dev/ttyACM0')
        self.declare_parameter('baud', 9600)
        port = self.get_parameter('port').value
        baud = self.get_parameter('baud').value
        # :경고: 아두이노 스케치에서 Serial.begin(9600)이니까 여기서도 9600!
        try:
            self.ser = serial.Serial(port, baudrate=baud, timeout=1)
            self.get_logger().info(f"Serial open: {port} @ {baud}")
        except serial.SerialException as e:
            self.get_logger().error(f"Serial open failed: {e}")
            raise
        # 무게 토픽 발행자
        self.pub = self.create_publisher(Float32, '/loadcell_weight', 10)
        # 0.05초마다 시리얼 읽기 시도
        self.timer = self.create_timer(0.05, self.read_serial)
    def read_serial(self):
        try:
            line = self.ser.readline().decode(errors='ignore').strip()
        except Exception as e:
            self.get_logger().warn(f"Serial read error: {e}")
            return
        if not line:
            return
        # 기대하는 형식: W:0.027
        if not line.startswith('W:'):
            # 형식 다른 줄은 무시
            return
        try:
            value_str = line[2:]  # 'W:' 뒤부터
            weight = float(value_str)
        except ValueError:
            self.get_logger().warn(f"Parse failed: '{line}'")
            return
        msg = Float32()
        msg.data = weight
        self.pub.publish(msg)
        # 디버그용 로그
        self.get_logger().info(f"publish weight = {weight:.3f} g")
def main(args=None):
    rclpy.init(args=args)
    node = LoadcellBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
if __name__ == '__main__':
    main()