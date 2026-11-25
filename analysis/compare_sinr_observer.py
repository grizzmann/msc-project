#!/usr/bin/env python3
"""Require identical original measurements and input parameters with an observer.

Compare a same-seed original control run and its opt-in Sinr_* counterpart.
The only allowed parameter changes are the observer's types and output path.
Vector IDs and run metadata can differ; original event/time/value tuples cannot.
"""
import argparse
import hashlib
import json
from pathlib import Path

from ntn_results import parse_sca, strip_net

NEW_STAT = "validMeasuredSinrDl"
TYPE_PARAMS = {"channelModelType", "nrChannelModelType", "typename", "sinrAuditFile"}


def vector_digests(path):
    declared, digests, counts = {}, {}, {}
    with Path(path).open() as stream:
        for line in stream:
            if line.startswith("vector "):
                parts = line.split()
                key = (strip_net(parts[2]), parts[3])
                if parts[3].startswith(NEW_STAT + ":"):
                    continue
                declared[parts[1]] = key
                digests[key], counts[key] = hashlib.sha256(), 0
            elif line[:1].isdigit():
                parts = line.split()
                key = declared.get(parts[0])
                if key is not None:
                    digests[key].update(("\t".join(parts[1:]) + "\n").encode())
                    counts[key] += 1
    return {key: (counts[key], value.hexdigest()) for key, value in digests.items()}


def scalar_records(path):
    records, current = {}, None
    with Path(path).open() as stream:
        for line in stream:
            parts = line.split()
            if parts[:1] in (["scalar"], ["statistic"]):
                current = (parts[0], strip_net(parts[1]), parts[2])
                if parts[2].startswith(NEW_STAT + ":"):
                    current = None
                elif parts[0] == "scalar":
                    records[current] = [" ".join(parts[3:])]
                    current = None
                else:
                    records[current] = []
            elif current is not None and parts[:1] in (["field"], ["bin"]):
                records[current].append(" ".join(parts))
    return records


def differences(left, right):
    return [str(key) for key in sorted(left.keys() | right.keys()) if left.get(key) != right.get(key)]


def compare(control, observed):
    left_params, _, _ = parse_sca(str(control) + ".sca")
    right_params, _, _ = parse_sca(str(observed) + ".sca")
    # Type substitutions are permitted only on the instrumented NIC modules.
    def input_params(params):
        return {key: value for key, value in params.items()
                if not (key[1] in TYPE_PARAMS and ".cellularNic" in key[0]
                        and (key[1] != "typename" or "ChannelModel[" in key[0] or ".channelModel[" in key[0]))}
    vectors = vector_digests(str(control) + ".vec")
    scalars = scalar_records(str(control) + ".sca")
    result = {"control": str(control), "observed": str(observed),
              "original_vectors_checked": len(vectors),
              "original_vector_samples_checked": sum(v[0] for v in vectors.values()),
              "original_scalar_records_checked": len(scalars),
              "parameter_differences": differences(input_params(left_params), input_params(right_params)),
              "vector_differences": differences(vectors, vector_digests(str(observed) + ".vec")),
              "scalar_differences": differences(scalars, scalar_records(str(observed) + ".sca"))}
    result["pass"] = not any(result[k] for k in ("parameter_differences", "vector_differences", "scalar_differences"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path, help="Run path without .sca/.vec extension")
    parser.add_argument("observed", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.control, args.observed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
