PHYWE_PARAMETER = {
    'P01': {
        'name':
        "Type of movement (free run, relative / absolute, reference run)",
        'description':
        "Type of movement (free run, relative / absolute, reference run)"
        " 0 = Rotational movement (ignoring limit switches)"
        " 1 = Hardware limit switches are monitoredfor XY tables or other"
        "     linear systems, \n"
        "      2 limit switches: "
        "      Mechanical zero and limit direction –Limit direction +"
        " 2 = Software limit switches are monitored"
        " 3 = Hardware and software limit switches are monitored",
        'default': 0},
    'P02': {
        'name':
        "Measuring units of movement",
        'description':
        """
        Measuring units of movement: only used for displaying

        1 = step
        2 = mm
        3 = inch
        4 = degree
        """,
        'default': 1},
    'P03': {
        'name':
        "Conversion factor for the thread.",
        'description':
        """
        Conversion factor for the thread. 1 step corresponds to ...
        If P03 = 1 (steps) the conversion factor is 1.
        Computing the conversion factor:
        Conversion factor = Thread / Number of steps per revolution \n \n
        Example:  4 mm thread pitch. 200-step motor = 400 steps/rev. in the
        half step mode. \n Conversion factor = 4/400 = 0.01
        """,
        'default': 1},
    'P04': {
        'name': "Start/stop frequency in Hz",
        'description':
        """
        Start/stop frequency

        The start/stop frequency is the maximum frequency to start or stop the
        motor without ramp. At higher frequen-cies, step losses or motor stop
        would be the result of a start or stop without ramp. The start/stop
        frequency depends on various factors: type of motor, load, mechanical
        system, power stage.The frequency is programmed in Hz.
        """,
        'default': 400},
    'P07': {
        'name': "Emergency stop ramp",
        'description':
        """
        Emergency stop ramp

        Input for I1AM0x in 4000 Hz/s steps and for I4XM01 in 1 Hz/s steps
        """,
        'default': 100000},
    'P08': {
        'name': "f_max M0P (mechanical zero point).",
        'description':
        """
        fmax M0P (mechanical zero point). Run frequency during initializing
        (referencing). Enter in Hz (integer value). I1AM0x: 40 000 maximum and
        I4XM01: 4 000 000 maximum""",
        'default': 4000},
    'P09': {
        'name': "Ramp MOP",
        'description':
        """
        Ramp M0P. Ramp during initializing, associated to parameter P08. Input
        for I1AM0x: in 4000 Hz/s steps and for I4XM01: in 1 Hz/s steps""",
        'default': 4000},
    'P10': {
        'name': "f_min MOP",
        'description':
        """
        fmin M0P. Run frequency for leaving the limit switch range Enter in
        Hz""",
        'default': 400},
    'P11': {
        'name': "M0P offset for limit switch direction +",
        'description':
        """
        M0P offset for limit switch direction + (away from 'LIMIT+' switch,
        towards 'LIMIT–' switch). Distance between reference point MØP and
        limit switch activation. \nUnit: is defined in parameter P02. P11>=0
        """,
        'default': 0},
    'P12': {
        'name': "M0P offset for limit switch direction -",
        'description':
        """
        M0P offset for limit switch direction – (away from 'LIMIT–' switch,
        towards 'LIMIT+' switch). Distance between reference point MØP and
        limit switch activation. \nUnit: is defined in parameter P02. P12>=0
        """,
        'default': 0},
    'P13': {
        "name": "Recovery time MØP",
        'description':
        """Recovery time MØP

        Time lapse during initializationEnter in msec""",
        'default': 20},
    'P14': {
        'name':
        "fmax Run frequency during program operation in Hz",
        'description':
        """
        fmax Run frequency during program operation. Enter in Hz (integer
        value). \nI1AM0x: 40 000 maximum\nI4XM01: 4 000 000 maximum.""",
        'default': 4000},
    'P15': {
        'name': "Ramp for run frequency (P14).",
        'description':
        """
        Ramp for run frequency (P14). Input for \nI1AM0x: in 4000 Hz/s steps.
        \nI4XM01: in 1 Hz/s steps.""",
        'default': 4000},
    'P16': {
        'name': 'Recovery time position in msec',
        'description':
        """
        Recovery time position.

        Time lapse after positioning. Input in msec.
        """,
        'default': 20},
    'P17': {
        'name': 'Boost',
        'description':
        """
        Boost (current is defined in P42).\n0 = off\n1 = on during motor run
        \n2 = on during acceleration and deceleration ramp.\n Remarks:The boost
        current is set in parameter P42 for internal power stages.  You can
        select with parameter P17 in which situation the controller switches to
        boost current. P17 = 1 means, the boost current always is switched on
        during motor run. During motor stand still the controller switches to
        stop current.""",
        'default': 0},
    # 'P18': {'description': "Internally used for linear interpolation",
    # 'default': None},
    'P19': {
        'name': "Encoder deviation M0P counter",
        'description':
        "Encoder deviation M0P counter",
        'default': None},
    'P20': {
        'name': 'Mechanical zero counter',
        'description':
        """Mechanical zero counter. This counter contains the number of steps
         referred to the mechanical zero (M0P). If the axis reaches the MØP,
         P20 will be set to zero.""",
        'default': 0},
    'P21': {
        'name': "Absolute counter.",
        'description':
        """Absolute counter.

        Encoder, multi turn and also for single turn.

        The value of P22 is extended  to P21 by software. Theencoder counters
        have a fixed resolution, e.g. 10 bit (for single-turn encoders:  the
        resolution is bits per turn), then the read value repeats. A saw tooth
        profile of the the numerical values is produced  during a
        continuous motor running. This course is 'straightened' by software.
        P20 and P21 will be scaled to the same value per revolution by P3 and
        P39 and are therefore directly comparable, see P36.""",
        'default': 0},
    'P22': {
        "name": "Encoder counter.",
        'description':
        """Encoder counter.

        Indicates the true absolute encoder position. Is only set for A/B
        encoders to zero (after reset), the absolute encoder remains the
        value.""",
        'default': 0},
    'P23': {
        'name': 'Software Limit Switch (Axial limiation pos. direction)',
        'description':
        """Software Limit Switch (Axial limitation  pos. direction +)

        If the distance is reached, the run in + direction is aborted.

        0 = no limitation""",
        'default': 0},
    'P24': {
        "name": "Software Limit Switch (Axial limitation  neg. direction).",
        'description':
        """Software Limit Switch (Axial limitation  neg. direction –).

        If the distance is reached, the run in – direction is aborted.

        0 = no limitation""",
        'default': 0},
    'P25': {
        "name": "Compensation for play.",
        'description':
        """Compensation for play.

        Indicates the distance,the target position in the selected direction is
        passed over and afterwards is started in reverse direction.

        0 = no compensation for play.
        """,
        'default': 0},
    'P26': {
        "name": "Data transfer rate",
        'description':
        """The data transfer rate is set by P26 (ONLY for SSIencoder), by
        which the encoder is read. The transferrate is dependent on the length
        of the cable by which the encoder is connected to the device. The
        shorter the cable, the encoder can more quickly be read.

        Data transfer rate 1 to 10 (= 100 to 1000 kHz)

        1 = 100 kHz
        2 = 200 kHz
        3 = 300 kHz
        4 = 400 kHz
        5 = 500 kHz
        6 = 600 kHz
        7 = 700 kHz
        8 = 800 kHz
        9 = 900 kHz
        10 = 1000 kHz""",
        'default': 1},

    'P27': {
        "name": "Limit switch type.",
        'description':
        """Limit switch type

        NCC: normally closed contact
        NOC: normally open contact

              Limit-  Center/Ref   Limit+
         0     NCC      NCC          NCC
         1     NCC      NCC          NOC
         2     NOC      NCC          NCC
         3     NOC      NCC          NOC
         4     NCC      NOC          NCC
         5     NCC      NOC          NOC
         6     NOC      NOC          NCC
         7     NOC      NOC          NOC
        """,
        'default': 0},
    'P28': {
        "name": "Power stage activation",
        'description':
        """
        Axis options

        0 = Power stage is deactivated after power on
        1 = Power stage is activated after power on
        """,
        'default': 0},
    # 'P29': {
    #     'description':
    #     """
    #     not used
    #     """,
    #     'default': None},
    # 'P30': {
    #     'description':
    #     """
    #     For I4XM01 only!

    #     Frequency band setting

    #     0 = manual
    #     1 = automatic

    #     Remark:  It is recommended to work with the automatic setting mode.
    #              For each run frequency (P14) and ramp (P15) the controller
    #              automatically selects suitable settings.
    #     """,
    #     'default': 1},
    # 'P31': {
    #     'description':
    #     """
    #     For I4XM01 only!

    #     Frequency and ramp predivider (only if P30 = 0, manual)

    #     This parameter changes the predivider which supplies the hardware
    #     (frequency generated) with a clock of 20 MHz derived.
    #     """,
    #     'default': 3},
    'P32': {
        "name": "Positioning ramp shape",
        'description':
        """
        Positioning ramp shape

        0 = s-shape
        1 = linear ramp

        Remark: The s-shape ramp can be modified with P33 parameter.
        """,
        'default': 1},
    'P33': {
        "name": "Arc value setting for s-shape ramp",
        'description':
        """
        Arc value setting for s-shape ramp

        Values: OMC: 1 to 8191
                TMC: 1 to 32767
        """,
        'default': 1},
    'P34': {
        "name": "Encoder type.",
        'description':
        """
        Encoder type.

        0 = no encoder
        1 = incremental 5.0 V
        2 = incremental 5.5 V
        3 = serial interface SSI binary Code 5.0 V
        4 = serial interface SSI binary Code 5.5 V
        5 = serial interface SSI Gray Code 5.0 V
        6 = serial interface SSI Gray Code 5.5 V
        7 = EnDat 5 V
        8 = EnDat 5.5 V
        9 = resolver
        10 = LVDT 4-wire
        11 = LVDT 5/6-wire
        12 = BiSS 5,0 V
        13 = BiSS 24,0 V
        """,
        'default': 0},
    'P35': {
        "name": "Encoder resolution for SSI and EnDat encoder",
        'description':
        """
        Encoder resolution for SSI and EnDat encoder

        Enter max. encoder resolution in Bit  (max. 48 Bit)

        Special feature EnDat: if the parameter is set to zero, the controller
        uses the resolution which is read from theconnected instrument.
        """,
        'default': 10},
    'P36': {
        "name": "Encoder function.",
        'description':
        """
        Encoder function.

        This parameter specifies the use of P21 as a pure counter or whether
        its value is continuously compared with the value of the P20 counter,
        if the counter valuesvary too much, the motion is aborted with an error
        message.

        0 = counter
        1 = counter+SFI
        """,
        'default': 0},
    'P37': {
        "name": "Encoder tolerance for SFI",
        'description':
        """
        Encoder tolerance for SFI

        Enter tolerance value for SFI evaluation

        Input: tolerance value for SFI-evaluation in the selected resolution
        (P3 * P20). If P21 is used for step failure indication the scale of the
        counter P20 * P3 must be equal to the scale of the counter P21 * P39i
        and P21 must be set to zero after initialization of the scaling (or can
        be set to the same value as P20).

        e.g. scaling to 360°/rev.: Motor 200 steps per revolution,
        1/20 step, -> P3 = 360 / 200 / 20 = 0.09,
        encoder 10 bit / rev. -> P39 = 360 / 2^10 = 0.3515625
        """,
        'default': 0},
    'P38': {
        "name": "Encoder preferential direction of rotation",
        'description':
        """
        Encoder preferential direction of rotation

        0 = + (positive)
        1 = – (negative)
        """,
        'default': 0},
    'P39': {
        "name": "Encoder conversion factor.",
        'description':
        """
        Encoder conversion factor.

        1 increment corresponds to ... .

        Computing the conversion factor:

        conversion factor = thread / encoder steps per revolution
        """,
        'default': 1},
    'P40': {
        "name": "Stop current",
        'description':
        """
        Stop current in 0.01 A r.m.s.steps depending on the power stage

        I1AM01: 0 to 250 (0 to 2.5 Ar.m.s.)
        I1AM02: 0 to 350 (0 to 3.5 Ar.m.s.)
        ZMX+:   0 to 630 (0 to 6.3 Ar.m.s.)
        MCD+:   0 to 63 (0 to 6.3 Ar.m.s.)
        APS:    0 to 350 (0 to 3.5 Ar.m.s.)
        MSX52:  0 to 280 (0 to 2.8 Ar.m.s.)
        MSX102: 0 to 560 (0 to 5.6 Ar.m.s.)
        MSX152: 0 to 840 (0 to 8.4 Ar.m.s.)
        """,
        'default': 2},
    'P41': {
        "name": "Run current in 0.01 Ar.m.s.steps",
        'description':
        """
        Run current in 0.01 Ar.m.s.steps

        I1AM01:   0 to 250 (0 to 2.5 Ar.m.s.)
        I1AM02:   0 to 350 (0 to 3.5 Ar.m.s.)
        ZMX+:     0 to 630 (0 to 6.3 Ar.m.s.)
        MCD+:     0 to 63 (0 to 6.3 Ar.m.s.)
        APS:      0 to 350 (0 to 3.5 Ar.m.s.)
        MSX52:    0 to 280 (0 to 2.8 Ar.m.s.)
        MSX102:   0 to 560 (0 to 5.6 Ar.m.s.)
        MSX152:   0 to 840 (0 to 8.4 Ar.m.s.)
        """,
        'default': 6},
    'P42': {
        "name": "Boost current in 0.01 Ar.m.s.steps",
        'description':
        """
        Boost current in 0.01 Ar.m.s.steps

        I1AM01:   0 to 250 (0 to 2.5 Ar.m.s.)
        I1AM02:   0 to 350 (0 to 3.5 Ar.m.s.)
        ZMX+:     0 to 630 (0 to 6.3 Ar.m.s.)
        MCD+:     0 to 63 (0 to 6.3 Ar.m.s.)
        APS:      0 to 350 (0 to 3.5 Ar.m.s.)
        MSX52:    0 to 280 (0 to 2.8 Ar.m.s.)
        MSX102:   0 to 560 (0 to 5.6 Ar.m.s.)
        MSX152:   0 to 840 (0 to 8.4 Ar.m.s.)
        """,
        'default': 10},
    'P43': {
        "name": "Current hold time in msec.",
        'description':
        """
        Current hold time in msec.
        """,
        'default': 20},
    # 'P44': {
    #     'description':
    #     """
    #     For I4XM01 only!

    #     Origin of the Control pulses for the axis

    #     0 = 1:1 (Input=Output)
    #     1 = from X
    #     2 = from Y
    #     3 = from Z
    #     4 = from U
    #     5 = from external
    #     """,
    #     'default': 0},
    'P45': {
        "name": "Step resolution  1 to 512",
        'description':
        """
        Step resolution  1 to 512

        0 = 1/1 step
        1 = 1/2 step
        2 = 1/2.5 step
        3 = 1/4 step
        4 = 1/5 step
        5 = 1/8 step
        6 = 1/10 step
        7   = 1/16 step
        8   = 1/20 step
        9   = 1/32 step
        10 = 1/64 step
        11 = 1/128 step
        12 = 1/256 step
        13 = 1/512 step (e.g. APS01)


        Important: for I1AM: step resolution from 1/1 to 1/128 stepP45 only
        applies to the INTERNAL power stages or power stages, which are
        connected via a bus (see chap. 9).
        """,
        'default': 3},
    'P49': {
        "name": "Power stage temperature in 1/10 °C",
        'description':
        """
        Power stage temperature in 1/10 °C
        """,
        'default': None},
    # 'P50': {
    #     'description':
    #     """
    #     Divider for Control pulses

    #     !!! only for I4XM01 !!!

    #     Control pulses Output=1/(n+1) * Control pulses Input

    #     0 : 1/(0+1)=11:
    #     1/(1+1)= 1/2
    #     2: 1/(2+1) =1/3
    #     3: 1/(3+1)=1/4
    #     4: 1/(4+1)=1/5
    #     5: 1/(5+1)=1/6
    #     """,
    #     'default': 'n=0'},
    # 'P51': {
    #     'description':
    #     """
    #     Pulse width: (n+1)*100 ns

    #     !!! only for I4XM01 !!!

    #     n: 0....255

    #     e.g. n=19:   (19+1)*100 ns=2000 ns= 2μs
    #     -> Fmax=1/(2*2 μs)=250 kHz
    #     """,
    #     'default': 'n=19'},
    'P53': {
        "name": "Power stage monitoring",
        'description':
        """
        Power stage monitoring

        0 = off
        1 = on
        """,
        'default': 1},
    'P54': {
        "name": "Motor temperature in 1/10 °C",
        'description':
        """
        Motor temperature in 1/10 °C

        -999999: Temperature module not existent
          -9999: negative overflow or temperature lower -220 °C at PT100
           9999: positive overflow or temperature higher +390 °C at PT100
        """,
        'default': -999999},
    'P55': {
        "name": "Motor temperature warning in 1/10 °C",
        'description':
        """
        Motor temperature warning in 1/10 °C

        If the motor warmed up to a defined temperature value, a warning
        occurs. We recommend to operate the motor until it is cooled again.
        """,
        'default': 0},
    'P56': {
        "name": "Motor temperature shut-off in 1/10 °C",
        'description':
        """
        Motor temperature shut-off in 1/10 °C

        If the motor warmed up to a defined temperature value, the controller
        switches off and the power stage must be reset.
        """,
        'default': 0},
    'P57': {
        "name": "Resolver voltage",
        'description':
        """
        Resolver voltage

        n=3...10 (Volt)
        """,
        'default': 3},
    'P58': {
        "name": "Resolver ratio (ratio of primary to secondary winding)",
        'description':
        """
        Resolver ratio (ratio of primary to secondary winding)

        0=1/8
        1=1/4
        2=1/2
        3=1
        4=2
        """,
        'default': 2},
}
