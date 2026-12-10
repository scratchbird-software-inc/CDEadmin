/** The terminals of each icon, keyed by "library:icon"; `grid` is the icon's width and height (its viewBox). */
export const ICON_TERMINALS = {
    "electrical-common@1:battery": {
        "grid": 24,
        "terminals": [
            {
                "id": "a",
                "x": 1,
                "y": 12,
                "side": "west"
            },
            {
                "id": "b",
                "x": 23,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:capacitor": {
        "grid": 24,
        "terminals": [
            {
                "id": "a",
                "x": 1,
                "y": 12,
                "side": "west"
            },
            {
                "id": "b",
                "x": 23,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:diode": {
        "grid": 24,
        "terminals": [
            {
                "id": "anode",
                "x": 1,
                "y": 12,
                "side": "west"
            },
            {
                "id": "cathode",
                "x": 23,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:fuse": {
        "grid": 24,
        "terminals": [
            {
                "id": "a",
                "x": 1,
                "y": 12,
                "side": "west"
            },
            {
                "id": "b",
                "x": 23,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:gate-and": {
        "grid": 24,
        "terminals": [
            {
                "id": "in1",
                "x": 1,
                "y": 9,
                "side": "west"
            },
            {
                "id": "in2",
                "x": 1,
                "y": 15,
                "side": "west"
            },
            {
                "id": "out",
                "x": 23,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:gate-xor": {
        "grid": 24,
        "terminals": [
            {
                "id": "in1",
                "x": 1,
                "y": 9,
                "side": "west"
            },
            {
                "id": "in2",
                "x": 1,
                "y": 15,
                "side": "west"
            },
            {
                "id": "out",
                "x": 23,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:ground": {
        "grid": 24,
        "terminals": [
            {
                "id": "pin",
                "x": 12,
                "y": 4,
                "side": "north"
            }
        ]
    },
    "electrical-common@1:inductor": {
        "grid": 24,
        "terminals": [
            {
                "id": "a",
                "x": 1,
                "y": 12,
                "side": "west"
            },
            {
                "id": "b",
                "x": 23,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:led": {
        "grid": 24,
        "terminals": [
            {
                "id": "anode",
                "x": 1,
                "y": 12,
                "side": "west"
            },
            {
                "id": "cathode",
                "x": 23,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:op-amp": {
        "grid": 24,
        "terminals": [
            {
                "id": "in1",
                "x": 1,
                "y": 9,
                "side": "west"
            },
            {
                "id": "in2",
                "x": 1,
                "y": 15,
                "side": "west"
            },
            {
                "id": "out",
                "x": 23,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:resistor": {
        "grid": 24,
        "terminals": [
            {
                "id": "a",
                "x": 1,
                "y": 12,
                "side": "west"
            },
            {
                "id": "b",
                "x": 23,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:switch-no": {
        "grid": 24,
        "terminals": [
            {
                "id": "a",
                "x": 1,
                "y": 18,
                "side": "west"
            },
            {
                "id": "b",
                "x": 23,
                "y": 18,
                "side": "east"
            }
        ]
    },
    "electrical-common@1:transistor-npn": {
        "grid": 24,
        "terminals": [
            {
                "id": "base",
                "x": 1,
                "y": 12,
                "side": "west"
            },
            {
                "id": "collector",
                "x": 18,
                "y": 1,
                "side": "north"
            },
            {
                "id": "emitter",
                "x": 18,
                "y": 23,
                "side": "south"
            }
        ]
    },
    "network-generic@1:load-balancer": {
        "grid": 24,
        "terminals": [
            {
                "id": "in",
                "x": 12,
                "y": 3.6,
                "side": "north"
            },
            {
                "id": "out1",
                "x": 3.2,
                "y": 18.5,
                "side": "west"
            },
            {
                "id": "out2",
                "x": 20.8,
                "y": 18.5,
                "side": "east"
            }
        ]
    },
    "pid-common@1:pump-centrifugal": {
        "grid": 24,
        "terminals": [
            {
                "id": "suction",
                "x": 11,
                "y": 2.5,
                "side": "north"
            },
            {
                "id": "discharge",
                "x": 21.5,
                "y": 13,
                "side": "east"
            }
        ]
    },
    "pid-common@1:tank-roof": {
        "grid": 24,
        "terminals": [
            {
                "id": "top",
                "x": 12,
                "y": 5,
                "side": "north"
            },
            {
                "id": "west",
                "x": 5,
                "y": 14.5,
                "side": "west"
            },
            {
                "id": "east",
                "x": 19,
                "y": 14.5,
                "side": "east"
            },
            {
                "id": "bottom",
                "x": 12,
                "y": 20,
                "side": "south"
            }
        ]
    },
    "pid-common@1:valve-control": {
        "grid": 24,
        "terminals": [
            {
                "id": "in",
                "x": 4,
                "y": 12,
                "side": "west"
            },
            {
                "id": "out",
                "x": 20,
                "y": 12,
                "side": "east"
            },
            {
                "id": "actuator",
                "x": 12,
                "y": 2,
                "side": "north"
            }
        ]
    },
    "pid-common@1:valve-gate": {
        "grid": 24,
        "terminals": [
            {
                "id": "in",
                "x": 4,
                "y": 12,
                "side": "west"
            },
            {
                "id": "out",
                "x": 20,
                "y": 12,
                "side": "east"
            },
            {
                "id": "actuator",
                "x": 12,
                "y": 4,
                "side": "north"
            }
        ]
    },
    "pid-common@1:valve-relief": {
        "grid": 24,
        "terminals": [
            {
                "id": "in",
                "x": 5,
                "y": 12,
                "side": "west"
            },
            {
                "id": "out",
                "x": 19,
                "y": 12,
                "side": "east"
            }
        ]
    },
    "pid-common@1:vessel-vertical": {
        "grid": 24,
        "terminals": [
            {
                "id": "top",
                "x": 12,
                "y": 2.2,
                "side": "north"
            },
            {
                "id": "west",
                "x": 7,
                "y": 12,
                "side": "west"
            },
            {
                "id": "east",
                "x": 17,
                "y": 12,
                "side": "east"
            },
            {
                "id": "bottom",
                "x": 12,
                "y": 21.8,
                "side": "south"
            }
        ]
    }
};
//# sourceMappingURL=icon-terminals.js.map