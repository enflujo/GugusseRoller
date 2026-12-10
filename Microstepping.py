"""Calibration for TMC2208 drivers in STEP/DIR mode."""

DIVISIONS = (2, 4, 8, 16)
CALIBRATION_PULSES = 1600
CALIBRATION_PULSE_RATE = 200


def profile_scale(motor):
    if "microstepping" not in motor and "profileMicrostepping" not in motor:
        return 1.0
    measured = motor.get("microstepping")
    reference = motor.get("profileMicrostepping")
    if type(measured) is not int or type(reference) is not int:
        raise ValueError("Motor calibration requires a measured and a reference division")
    if measured not in DIVISIONS or reference not in DIVISIONS:
        raise ValueError("Invalid motor microstepping division")
    return measured / reference
