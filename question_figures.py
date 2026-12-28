"""The figures of the research front page (HERO), the research questions (QUESTIONS) and the students' work (WORKS).

Each entry is (accessible description, caption, SVG content), drawn with the marks and roles of project_figures.py:
.ln the subject, .hot the point the question turns on, .dim what supports them. QUESTIONS is keyed by question id
(research.json), WORKS by work id (students.json).
"""
from math import cos, log10, pi, radians, sin

from project_figures import arrow, box, dot, draw_figure, line, tex, text


def ellipse(cx, cy, rx, ry, cls='ln'):
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" class="{cls}"/>'


def curve(points, cls='ln'):
    return '<path d="M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in points) + f'" class="{cls}"/>'


def axes(x0, y0, x1, y1):
    return arrow(x0, y0, x1, y0, 'dim') + arrow(x0, y0, x0, y1, 'dim')


def dial(x, y, angle, cls='ln', r=20):
    """A meter whose pointer leans by `angle` degrees from the vertical."""
    a = radians(angle)
    return (f'<path d="M{x - r},{y} A{r},{r} 0 0 1 {x + r},{y} Z" class="ln"/>'
            + line(x, y, round(x + (r - 5) * sin(a), 1), round(y - (r - 5) * cos(a), 1), cls))


def hero():
    # Above, two analysers at relative angle θ on the halves of a singlet; below, E(θ) = −cos θ for the singlet and
    # E(θ) = 2θ/π − 1 for two opposite spins fixed in advance, each analyser reading the sign of its component.
    def analyser(cx, angle, name):
        a = radians(angle)
        dx, dy = 40 * sin(a), 40 * cos(a)
        tip = arrow(round(cx - dx, 1), round(94 + dy, 1), round(cx + dx, 1), round(94 - dy, 1), 'hot')
        return f'<circle cx="{cx}" cy="94" r="50" class="body"/>' + tip + tex(round(cx + 65 * sin(a), 1), round(99 - 65 * cos(a), 1), name, name, 'hot-label')
    x, y = (lambda t: 90 + 380 * t / pi), (lambda e: 306 - 72 * e)
    steps = [pi * i / 60 for i in range(61)]
    out = analyser(76, 0, 'a') + analyser(484, 45, 'b')
    out += line(484, 94, 484, 48, 'dim dash') + '<path d="M484,68 A26,26 0 0 1 502.4,75.6" class="dim"/>' + tex(497, 62, r'\theta', 'θ', 'small')
    out += arrow(266, 94, 134, 94) + arrow(294, 94, 426, 94) + dot(280, 94, 'hotpt', 8)
    out += tex(280, 70, r'\tfrac{1}{\sqrt2}\left(\ket{01}-\ket{10}\right)', '(|01⟩ − |10⟩)/√2') + text(280, 126, 'entangled pair', 'small')
    out += arrow(90, 306, 496, 306, 'dim') + line(90, 226, 90, 386, 'dim')
    out += ''.join(line(round(x(t), 1), 302, round(x(t), 1), 310, 'dim') for t in (pi / 2, pi))
    out += curve([(x(t), y(2 * t / pi - 1)) for t in (0, pi)], 'dim dash') + curve([(x(t), y(-cos(t))) for t in steps], 'hot')
    out += tex(76, 239, '1', '1', 'small', 'end') + tex(76, 311, '0', '0', 'small', 'end') + tex(76, 383, '-1', '−1', 'small', 'end')
    out += tex(280, 332, r'\pi/2', 'π/2', 'small') + tex(470, 332, r'\pi', 'π', 'small') + tex(510, 311, r'\theta', 'θ', '', 'start')
    out += text(104, 230, 'correlation', 'small', 'start') + tex(372, 236, r'-\cos\theta', '−cos θ', 'hot-label', 'end')
    return out + text(208, 376, 'entangled', 'hot-label', 'start') + text(232, 292, 'fixed in advance', 'small', 'end')


def measurement_outcomes():
    return (tex(40, 105, r'\alpha\ket{0}+\beta\ket{1}', 'α|0⟩ + β|1⟩', '', 'start') + arrow(146, 92, 186, 58) + arrow(146, 108, 186, 142)
            + dial(214, 66, -45) + dial(214, 154, 45) + tex(246, 62, r'\alpha', 'α') + tex(246, 150, r'\beta', 'β') + text(214, 108, '+', 'big')
            + arrow(248, 100, 294, 100, 'hot dash') + text(271, 88, '?', 'big hot-label') + dial(324, 110, -45, 'hot') + text(324, 134, 'one record', 'small'))


def quantum_correlations():
    x = lambda s: 36 + 72 * s
    rows = [(2, 56, 'ln', 'local'), (2 * 2 ** .5, 96, 'hot', 'quantum'), (4, 136, 'dim', 'no signalling')]
    out = arrow(36, 164, 344, 164, 'dim')
    for s, y, cls, name in rows:
        out += line(36, y, round(x(s), 1), y, cls) + line(round(x(s), 1), y - 7, round(x(s), 1), 164, cls + (' dash' if cls != 'dim' else ''))
        out += text(42, y - 9, name, 'small' + (' hot-label' if cls == 'hot' else ''), 'start')
    return (out + tex(180, 184, '2', '2') + tex(round(x(2 * 2 ** .5), 1), 184, r'2\sqrt2', '2√2', 'hot-label') + tex(324, 184, '4', '4')
            + tex(36, 184, '0', '0') + tex(344, 150, '|S|', '|S|'))


def classical_emergence():
    out = ''
    for k in range(8):
        a = 2 * pi * k / 8 + pi / 8
        px, py = 180 + 66 * cos(a), 96 + 66 * sin(a)
        read = k in (0, 3, 5)
        out += line(round(180 + 17 * cos(a), 1), round(96 + 17 * sin(a), 1), round(px - 10 * cos(a), 1), round(py - 10 * sin(a), 1), 'dim')
        out += dot(round(px, 1), round(py, 1), 'ring', 10)
        out += line(round(px - 5 * sin(pi / 4), 1), round(py + 5 * cos(pi / 4), 1), round(px + 5 * sin(pi / 4), 1), round(py - 5 * cos(pi / 4), 1), 'hot')
        if read:
            ex, ey = 180 + 128 * cos(a), 96 + (66 * sin(a) if k != 5 else 66 * sin(a))
            side = 1 if cos(a) > 0 else -1
            out += arrow(round(px + side * 14, 1), round(ey, 1), round(px + side * 52, 1), round(ey, 1)) + text(round(px + side * 58, 1), round(ey + 4.5, 1), 'reader', 'small', 'start' if side > 0 else 'end')
    return out + dot(180, 96, 'pt', 15) + text(180, 194, 'one state, many records', 'small')


def gravity():
    out = ''.join(dot(x, y, 'ring', 13) for x in (76, 136, 224, 284) for y in (92,))
    out += line(89, 92, 123, 92, 'dim dash') + line(237, 92, 271, 92, 'dim dash')
    out += '<path d="M136,74 C150,40 210,40 224,74" class="hot"/><path d="M76,110 C110,172 250,172 284,110" class="dim"/>'
    out += text(180, 38, 'nearer: more phase', 'small hot-label') + text(180, 178, 'farther: less phase', 'small')
    return out + tex(106, 126, 'm_1', 'm₁') + tex(254, 126, 'm_2', 'm₂') + text(180, 97, 'gravity', 'small')


def composite():
    grid = lambda x0, y0, n: ''.join(dot(x0 + 24 * i, y0 + 24 * j, 'pt', 4.5) for i in range(n) for j in range(n))
    return (text(88, 26, 'complex amplitudes', 'small') + grid(52, 54, 4) + tex(88, 164, r'4\times4=16', '4 × 4 = 16')
            + text(268, 26, 'real amplitudes', 'small') + grid(232, 66, 3) + dot(316, 90, 'hotpt', 5.5) + tex(268, 164, r'3\times3=9<10', '3 × 3 = 9 < 10', 'hot-label')
            + line(178, 36, 178, 172, 'dim'))


def computational_power():
    return (ellipse(180, 100, 168, 90, 'dim') + ellipse(150, 118, 104, 62, 'hot') + ellipse(118, 122, 52, 28, 'body')
            + '<path d="M66,122 C66,60 190,20 264,48 C322,72 286,130 214,140 C160,150 66,170 66,122" class="dim dash"/>'
            + tex(118, 127, r'\mathsf{P}', 'P') + tex(150, 173, r'\mathsf{BQP}', 'BQP', 'hot-label') + tex(262, 76, r'\mathsf{NP}', 'NP')
            + tex(291, 140, r'\mathsf{PSPACE}', 'PSPACE') + dot(190, 96, 'hotpt', 4.5) + text(190, 84, 'factoring', 'small'))


def simulation():
    return (box(14, 72, 92, 46, 'prepare') + box(134, 72, 92, 46, 'evolve') + arrow(106, 95, 132, 95) + arrow(226, 95, 252, 95)
            + '<rect x="254" y="72" width="92" height="46" rx="3" class="hot"/>' + text(300, 99.5, 'measure') + tex(180, 54, r'e^{-iHt}', 'e^(−iHt)')
            + tex(60, 54, r'\ket{\psi_0}', '|ψ₀⟩') + tex(300, 54, r'\langle O\rangle\pm\epsilon', '⟨O⟩ ± ε', 'hot-label') + text(60, 142, 'can be hard', 'small')
            + text(180, 142, 'efficient', 'small') + tex(300, 144, r'\sim1/\epsilon^2', '~ 1/ε²', 'hot-label') + text(300, 164, 'repetitions', 'small'))


def fault_tolerance():
    # The logical error (p/p_th)^((d+1)/2) for p/p_th = 1/4, 1/2 and 5/4, on a logarithmic vertical axis.
    x, y = (lambda d: 60 + 24 * (d - 3)), (lambda r, d: 66 - 26 * (d + 1) / 2 * log10(r) * .75)
    out = axes(48, 164, 330, 20)
    for r, cls in ((1.25, 'dim'), (.5, 'ln'), (.25, 'hot')):
        ds = [d for d in range(3, 14, 2)]
        out += curve([(x(d), y(r, d)) for d in ds], cls) + ''.join(dot(x(d), round(y(r, d), 1), {'dim': 'ring', 'ln': 'pt', 'hot': 'hotpt'}[cls], 3.5) for d in ds)
    return (out + text(56, 24, 'logical error', 'small', 'start') + text(330, 184, 'code distance', 'small', 'end') + tex(334, 53, r'p>p_{\rm th}', 'p > p_th')
            + tex(334, 124, r'p<p_{\rm th}', 'p < p_th', 'hot-label'))


def entanglement_conversion():
    pairs = lambda x, ys, cls: ''.join(line(x, y, x + 34, y, 'hot') + dot(x, y, cls, 4.5) + dot(x + 34, y, cls, 4.5) for y in ys)
    return (pairs(26, range(48, 149, 20), 'pt') + pairs(300, (78, 98, 118), 'pt') + arrow(76, 98, 124, 98) + arrow(236, 98, 284, 98)
            + '<rect x="130" y="62" width="100" height="72" rx="3" class="body"/>' + tex(180, 103, r'\rho^{\otimes n}', 'ρ⊗ⁿ') + text(43, 176, 'spent', 'small')
            + text(317, 146, 'recovered', 'small') + tex(100, 84, 'E_C', 'E_C') + tex(260, 84, 'E_D', 'E_D', 'hot-label'))


def channel_capacity():
    return (axes(50, 160, 330, 20) + line(50, 40, 170, 160) + line(170, 160, 290, 160, 'hot') + line(50, 40, 290, 160, 'dim dash') + dot(170, 160, 'hotpt')
            + text(58, 24, 'capacity', 'small', 'start') + tex(38, 45, '1', '1') + tex(170, 184, r'\tfrac12', '½', 'hot-label') + tex(290, 182, '1', '1')
            + tex(344, 165, 'p', 'p') + text(196, 98, 'classical', 'small', 'start') + text(60, 146, 'quantum', 'small', 'start'))


def recoverable():
    return (tex(24, 81, r'\ket{\psi}', '|ψ⟩') + arrow(44, 76, 84, 76) + box(86, 52, 78, 48, 'noise') + arrow(164, 76, 214, 76) + box(216, 52, 78, 48, 'recovery')
            + arrow(294, 76, 324, 76) + tex(342, 81, r'\ket{\psi}', '|ψ⟩') + arrow(125, 100, 125, 146, 'hot dash')
            + text(125, 166, 'environment', 'small') + text(140, 130, 'learns nothing', 'small hot-label', 'start'))


def three_particles():
    def triple(cx, pair):
        a, b, c = (cx - 38, 104), (cx + 38, 104), (cx, 48)
        out = line(cx - 31, 94, cx - 7, 58, 'dim dash') + line(cx + 31, 94, cx + 7, 58, 'dim dash')
        out += line(*a, *b, 'hot') if pair else ''
        out += dot(*a, r=8) + dot(*b, r=8) + dot(*c, 'ring', 8)
        return out + line(cx - 5, 43, cx + 5, 53, 'dim') + line(cx + 5, 43, cx - 5, 53, 'dim')
    return (triple(92, False) + triple(268, True) + tex(92, 26, r'\mathrm{GHZ}', 'GHZ') + tex(268, 26, r'\mathrm{W}', 'W') + line(180, 24, 180, 170, 'dim')
            + text(92, 140, 'one lost,', 'small') + text(92, 156, 'nothing remains', 'small') + text(268, 140, 'one lost,', 'small')
            + text(268, 156, 'a pair remains', 'small hot-label'))


def scalable_control():
    xs, ys = [60 + 40 * i for i in range(7)], (44, 84, 124)
    out = ''.join(line(a, y, b, y, 'dim') for y in ys for a, b in zip(xs, xs[1:])) + ''.join(line(x, a, x, b, 'dim') for x in xs for a, b in zip(ys, ys[1:]))
    out += ''.join(line(180, 84, x, y, 'hot dash') for x, y in ((140, 84), (220, 84), (180, 44), (180, 124)))
    out += ''.join(dot(x, y, 'ring', 7) for x in xs for y in ys) + dot(180, 84, 'hotpt', 8)
    return out + arrow(180, 166, 180, 136, 'hot') + text(190, 164, 'control', 'small hot-label', 'start') + text(60, 164, 'neighbours', 'small', 'start')


def network():
    xs = [30, 105, 180, 255, 330]
    out = '<path d="M30,68 C100,8 260,8 330,68" class="dim dash"/>' + text(180, 58, 'direct: loss grows exponentially', 'small')
    out += ''.join(line(a + 9, 112, b - 9, 112) for a, b in zip(xs, xs[1:])) + ''.join(dot(x, 112, 'pt' if x in (30, 330) else 'ring', 9) for x in xs)
    out += '<path d="M30,126 C60,164 300,164 330,126" class="hot"/>' + tex(30, 94, 'A', 'A') + tex(330, 94, 'B', 'B')
    return out + text(180, 94, 'repeaters', 'small') + text(180, 176, 'swapping joins the short links', 'small hot-label')


def sensing():
    # Uncertainty on logarithmic axes: slopes −1/2 and −1, and 1/N error that settles to a constant factor under 1/√N.
    x, y = (lambda u: 54 + 88 * u), (lambda v: 36 + 42 * v)
    noisy = lambda u: -log10((10 ** (-2 * u) + 10 ** (-u) * .06) ** .5)
    us = [i / 20 for i in range(59)]
    return (axes(48, 168, 336, 20) + curve([(x(0), y(0)), (x(2.9), y(1.45))]) + curve([(x(0), y(0)), (x(2.9), y(2.9))], 'dim dash')
            + curve([(x(u), y(noisy(u))) for u in us], 'hot') + text(56, 24, 'uncertainty', 'small', 'start') + text(336, 188, 'particles', 'small', 'end')
            + tex(290, 78, r'1/\sqrt N', '1/√N') + tex(196, 146, '1/N', '1/N', '', 'end') + text(342, 138, 'with noise', 'small hot-label', 'end'))


def congestion_free():
    xs = [40, 96, 152, 208, 264, 320]
    out = ''.join(line(a + 11, 100, b - 11, 100, 'dim') for a, b in zip(xs, xs[1:]))
    out += '<path d="M40,86 C60,46 244,46 264,82" class="ln"/><polyline points="256.2,77.2 264,82 264,72.8" class="ln"/>'
    out += '<path d="M96,114 C116,154 300,154 320,118" class="hot"/><polyline points="312.2,122.8 320,118 320,127.2" class="hot"/>'
    out += ''.join(dot(x, 100, 'pt' if x in (40, 264) else 'hotpt' if x in (96, 320) else 'ring', 11) for x in xs)
    return out + text(152, 44, 'bus 1', 'small') + text(208, 164, 'bus 2', 'small hot-label')


def qaoa_locality():
    xs = [36 + 48 * i for i in range(7)]
    out = ''.join(line(a, 116, b, 116, 'dim') for a, b in zip(xs, xs[1:]))
    out += '<rect x="66" y="96" width="132" height="40" rx="20" class="body"/>' + '<path d="M132,104 C160,36 290,36 324,104" class="hot"/><path d="M132,104 C150,64 260,64 276,104" class="hot"/>'
    return out + ''.join(dot(x, 116, 'pt', 6) for x in xs) + text(132, 158, 'reach of one layer', 'small') + text(230, 40, 'shortcuts', 'small hot-label')


def assisted_teleportation():
    return (dot(70, 136, 'pt', 10) + dot(290, 136, 'pt', 10) + line(82, 136, 278, 136, 'dim dash') + dot(180, 48, 'hotpt', 10)
            + line(172, 56, 79, 128, 'hot') + line(188, 56, 281, 128, 'hot') + text(180, 28, 'Bank', 'hot-label') + text(70, 166, 'Alice') + text(290, 166, 'Bob')
            + tex(180, 160, r'\cos\theta\ket{00}+\sin\theta\ket{11}', 'cos θ|00⟩ + sin θ|11⟩', 'small'))


def cnot_count():
    # A general two-qubit gate as three CNOTs between one-qubit gates.
    out = '<rect x="20" y="58" width="58" height="84" rx="3" class="body"/>' + tex(49, 106, 'U', 'U') + text(100, 106, '=', 'big')
    out += line(120, 76, 346, 76, 'dim') + line(120, 124, 346, 124, 'dim')
    out += ''.join(f'<rect x="{x}" y="{y - 11}" width="22" height="22" rx="3" class="body"/>' for x in (128, 190, 252, 314) for y in (76, 124))
    for x in (170, 232, 294):
        out += line(x, 76, x, 133, 'hot') + dot(x, 76, 'hotpt', 4.5) + f'<circle cx="{x}" cy="124" r="9" class="hot"/>' + line(x - 9, 124, x + 9, 124, 'hot')
    return out + text(232, 164, 'three CNOT gates', 'small hot-label')


HERO = ('A source sends the halves of an entangled pair to two analysers set at a relative angle theta. Below, their correlation follows minus cosine theta, '
        'while two opposite spins fixed in advance give only a straight line.',
        'Two particles share one state, and neither has a definite state of its own. Measured far apart, they are correlated more strongly than any pair of answers '
        'fixed in advance could be. The dashed line is the simplest such pair, two opposite classical spins.', hero)

QUESTIONS = {
    'measurement-outcomes': ('A superposition leads to two branches with different pointer positions; a dashed arrow with a question mark leads to one record.',
                             'The equation keeps both pointer positions. The laboratory notebook has one.', measurement_outcomes),
    'quantum-correlations': ('Three bars for the CHSH value S: local models reach 2, quantum theory 2 root 2, and no-signalling alone 4.',
                             'Nature exceeds the classical bound and stops short of what relativity alone would allow.', quantum_correlations),
    'classical-emergence': ('A system surrounded by eight fragments of its environment, each holding the same record; three readers each read a different fragment.',
                            'A fact is classical when many can learn it independently and none disturbs it.', classical_emergence),
    'gravity-and-quantum-theory': ('Two masses, each in a superposition of two positions; the nearer pair of positions gains more gravitational phase than the farther.',
                                   'Each mass is in two places at once, and its gravitational phase depends on where the other one is.', gravity),
    'composite-quantum-systems': ('For complex amplitudes 4 times 4 local parameters give all 16 of a pair of qubits; for real amplitudes 3 times 3 gives 9 of the 10 needed.',
                                  'With complex amplitudes, local measurements determine the whole. With real ones, a parameter escapes them.', composite),
    'computational-power': ('Regions for the classes P, BQP, NP and PSPACE: P lies inside BQP, BQP inside PSPACE, and NP overlaps BQP, with factoring in both.',
                            'The relations believed to hold. That these classes differ at all has not been proved.', computational_power),
    'simulation-and-prediction': ('Three stages: prepare a state, evolve it, measure an observable to precision epsilon with about one over epsilon squared repetitions.',
                                  'Nature evolves without effort. A prediction must also be prepared and read out.', simulation),
    'fault-tolerant-resources': ('Logical error against code distance on a logarithmic scale: it falls below the threshold and rises above it.',
                                 'Below the threshold, a larger code is a quieter one. Above it, size only adds noise.', fault_tolerance),
    'entanglement-conversion': ('Six entangled pairs are spent to form copies of a mixed state, and three pairs are recovered from it.',
                                'Some mixed states cost more entanglement to make than they ever give back.', entanglement_conversion),
    'channel-capacity': ('Capacity of the erasure channel against erasure probability p: the quantum capacity falls to zero at one half, the classical capacity at one.',
                         'When half is erased, the environment knows as much as the receiver, and nothing quantum gets through.', channel_capacity),
    'recoverable-information': ('A state passes through noise and then recovery, and returns intact when the environment learns nothing about it.',
                                'What the world has not learned about a state can still be restored.', recoverable),
    'three-particle-states': ('Two triples of particles, each losing one. In the GHZ state the remaining two are not entangled; in the W state they are.',
                              'Two ways of being bound together, told apart by what survives a loss.', three_particles),
    'scalable-quantum-control': ('A grid of qubits in which a control signal sent to one also reaches its four neighbours.',
                                 'To address one part of a large system without touching the rest becomes harder as the system grows.', scalable_control),
    'quantum-network-limits': ('A direct link from A to B suffers exponential loss; a chain of repeaters joins short entangled links into one long one.',
                               'An unknown state cannot be amplified, so distance has to be crossed in short entangled steps.', network),
    'sensing-under-noise': ('Uncertainty against particle number on logarithmic axes: one over root N, one over N, and a noisy curve that starts along the second and ends parallel to the first.',
                            'Entanglement sharpens a measurement until noise restores the ordinary scaling, leaving a constant factor.', sensing),
}

WORKS = {
    'congestion-free-routing': ('A line of six sites with two overlapping routes, each on its own bus.',
                                'Two signals cross the same sites without meeting, each on its own energy levels.', congestion_free),
    'qaoa-locality': ('A path of seven vertices: one layer reaches the neighbours of a vertex, and shortcuts reach the far end.',
                      'A shallow circuit sees only nearby vertices. Shortcuts bring distant ones into reach.', qaoa_locality),
    'assisted-teleportation': ('Alice and Bob share a weakly entangled pair, and a third party, the Bank, shares entanglement with both.',
                               'A third party lends the entanglement that Alice and Bob’s pair lacks.', assisted_teleportation),
    'cnot-minimization': ('A two-qubit gate U written as three CNOT gates between layers of one-qubit gates.',
                          'Three CNOT gates and one-qubit rotations suffice for any gate on two qubits.', cnot_count),
}


def hero_figure():
    return draw_figure(HERO, '0 0 560 400', 'research-hero-figure')


def question_figure(qid):
    return draw_figure(QUESTIONS[qid])


def work_figure(wid):
    return draw_figure(WORKS[wid])
