#!/usr/bin/env python3
"""Run --prefilter with Python, actual point counting with sage -python.
Public deterministic search; single writer only. Resume using params.json.
"""
import argparse
import json
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter


@contextmanager
def timed(label):
    start = perf_counter()
    print(f'[debug] {label}: started', file=sys.stderr, flush=True)
    try:
        yield
    finally:
        print(f'[debug] {label}: elapsed {perf_counter()-start:.3f}s',
              file=sys.stderr, flush=True)


def save(path, doc):
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as f:
        tmp = f.name
        json.dump(doc, f, indent=2, sort_keys=True)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def prefilter(p, A):
    # Necessary for a=-1 complete Edwards model with B_M=1.
    # Legendre tests: A+2 square, A-2 nonsquare.
    return (pow(A+2, (p-1)//2, p) == 1 and
            pow(A-2, (p-1)//2, p) == p-1)


def embedding_degree(p, q):
    # Factor q-1 exactly, then strip factors from the order.
    k = q-1
    for ell, _ in (q-1).factor(proof=True):
        while k % ell == 0 and pow(int(p), int(k//ell), int(q)) == 1:
            k //= ell
    return k


def cm_discriminant(t, p):
    # Fundamental discriminant of Q(sqrt(t^2-4p)), not the raw trace discriminant.
    sf = -1
    for ell, exponent in (4*p-t*t).factor(proof=True):
        if exponent % 2:
            sf *= ell
    return sf if sf % 4 == 1 else 4*sf


def has_rational_three_torsion(A, p, x):
    # A rational root of psi_3 means E or its quadratic twist has 3-torsion.
    psi3 = 3*x**4 + 4*A*x**3 + 6*x**2 - 1
    return psi3.gcd(pow(x, int(p), psi3)-x).degree() > 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--json', default='params.json', type=Path)
    ap.add_argument('--prefilter', action='store_true', help='only find first plausible A; no point counting')
    ap.add_argument('--max-candidates', type=int, default=0, help='number of A values to process this invocation; 0 = unlimited')
    args = ap.parse_args()
    if args.max_candidates < 0:
        ap.error('max-candidates must be nonnegative')
    path = args.json
    config = json.loads(Path('config.json').read_text())
    A_start = config['A_start']
    A_step = config['A_step']
    cofactor = config['cofactor']
    twist_cofactor = config['twist_cofactor']
    embedding_degree_min = config['embedding_degree_min']
    min_cm_discriminant = int(config['min_cm_discriminant_exclusive'])
    if config['a'] != -1:
        raise ValueError('only the a=-1 Edwards model is supported')
    if not all(type(value) is int and value > 0 for value in
               (A_start, A_step, cofactor, twist_cofactor, embedding_degree_min)):
        raise ValueError('A_start, A_step, cofactors and embedding_degree_min must be positive integers')
    if A_start <= 2 or min_cm_discriminant < 0:
        raise ValueError('invalid curve search parameters')
    doc = json.loads(path.read_text())
    field = doc['step1']['field']
    p = int(field['p'])
    c = int(field['c'])
    bits = field['bits']
    if bits < 3 or p.bit_length() != bits or p != 2**bits-c or c < 3 or c % 8 != 3:
        raise ValueError('invalid field')
    if args.prefilter:
        A = A_start
        with timed('prefilter'):
            while A < p and not prefilter(p, A):
                A += A_step
        if A >= p:
            raise RuntimeError('no candidate')
        print('first A passing necessary conditions:', A)
        return
    # Record search inputs only to decide whether a checkpoint can be reused.
    inputs = {'p': str(p), 'c': str(c), 'bits': bits,
              'A_start': A_start, 'A_step': A_step, 'a': config['a'],
              'cofactor': cofactor, 'twist_cofactor': twist_cofactor,
              'embedding_degree_min': embedding_degree_min,
              'min_cm_discriminant_exclusive': str(min_cm_discriminant)}
    step2 = doc.get('step2', {})
    removed_validation = 'field_validation' in step2
    step2.pop('field_validation', None)
    if 'curve' in step2:
        removed = removed_validation
        for key in ('checkpoint', 'inputs', 'curve_search', 'curve_prefilter'):
            if key in step2:
                del step2[key]
                removed = True
        if removed:
            save(path, doc)
            print('curve already selected; obsolete metadata removed')
            return
        print('curve already selected; no changes')
        return
    # Preserve unfinished searches written before checkpoints were grouped.
    step2.pop('curve_prefilter', None)
    if 'checkpoint' not in step2 and 'inputs' in step2:
        step2['checkpoint'] = {key: step2.pop(key) for key in
                               ('inputs', 'curve_search') if key in step2}
    checkpoint = step2.get('checkpoint', {})
    checkpoint.pop('curve_prefilter', None)
    if checkpoint.get('inputs') != inputs:
        checkpoint = {'inputs': inputs}
        step2 = {'checkpoint': checkpoint}
    try:
        from sage.all import ZZ, GF, EllipticCurve, proof
    except ImportError as e:
        raise SystemExit('Use sage -python 02_curve.py (SageMath required).') from e
    proof.all(True)
    p = ZZ(p)
    with timed('field primality proof'):
        if not p.is_prime(proof=True):
            raise ValueError('field candidate is composite')
    with timed('field minimality verification'):
        if any((ZZ(2)**bits-i).is_prime(proof=True) for i in range(3,c,8)):
            raise ValueError('field candidate is not minimal')
    doc = {'step1': doc['step1'], 'step2': step2}
    F = GF(p)
    from sage.all import PolynomialRing
    x = PolynomialRing(F, 'x').gen()
    state = checkpoint.setdefault('curve_search', {'next_A':str(A_start),'tested':0,'point_counts':0,'status':'in_progress'})
    A = int(state['next_A'])
    if A < A_start or (A-A_start) % A_step != 0 or state['tested'] != (A-A_start)//A_step:
        raise ValueError('invalid checkpoint; delete step2 to restart')
    save(path, doc)
    remaining = args.max_candidates
    while A < p and (args.max_candidates == 0 or remaining > 0):
        candidate_start = perf_counter()
        accepted = None
        counted = False
        if prefilter(int(p), A):
            E = EllipticCurve(F, [0,F(A),0,1,0])
            if has_rational_three_torsion(A, p, x):
                N = ZZ(0)
            else:
                with timed(f'A={A} point counting'):
                    N = ZZ(E.__pari__().ellsea(-2))
                counted = N != 0
            if N == 0:
                state['tested'] += 1
                state['point_counts'] += int(counted)
                state['next_A'] = str(A+A_step)
                save(path, doc)
                print(f'rejected A = {A} by small-factor filter; elapsed {perf_counter()-candidate_start:.3f}s', flush=True)
                A += A_step
                remaining -= 1
                continue
            Nt = 2*(p+1)-N
            t = p+1-N
            if t not in (-1,0,1) and N%cofactor == 0 and Nt%twist_cofactor == 0:
                q, qt = N//cofactor, Nt//twist_cofactor
                with timed(f'A={A} subgroup primality proofs'):
                    prime_orders = (q > max(cofactor, twist_cofactor) and qt > max(cofactor, twist_cofactor) and q.is_prime(proof=True) and qt.is_prime(proof=True))
                if prime_orders:
                    with timed(f'A={A} CM discriminant'):
                        D = cm_discriminant(t,p)
                    if abs(D) > min_cm_discriminant:
                        with timed(f'A={A} embedding degrees'):
                            k, kt = embedding_degree(p,q), embedding_degree(p,qt)
                        if k >= embedding_degree_min and kt >= embedding_degree_min:
                            d = -(F(A)-2)/(F(A)+2)
                            if d.is_square() or d == 0 or d == -1:
                                raise RuntimeError('unexpected Edwards model')
                            accepted = {'A':str(A),'a':str(config['a']),'d':str(ZZ(d)),
                                'montgomery_B':'1','order':str(N),'q':str(q),'cofactor':cofactor,
                                'twist_order':str(Nt),'twist_q':str(qt),'twist_cofactor':twist_cofactor,
                                'trace':str(t),'cm_fundamental_discriminant':str(D),
                                'embedding_degree':str(k),'twist_embedding_degree':str(kt),
                                'status':'validated_sage','point_count_algorithm':'pari',
                                'prime_orders_proven':True}
        # Save only after all tests for this A finish; interruption redoes this A.
        state['tested'] += 1
        state['point_counts'] += int(counted)
        state['next_A'] = str(A+A_step)
        if accepted is not None:
            step2['curve'] = accepted
            del step2['checkpoint']
            save(path,doc)
            print(f'selected A = {A}; elapsed {perf_counter()-candidate_start:.3f}s', flush=True)
            return
        save(path,doc)
        if counted:
            print(f'rejected A = {A}; elapsed {perf_counter()-candidate_start:.3f}s', flush=True)
        A += A_step
        remaining -= 1
    print('no accepted curve yet; checkpoint saved at A =', A, flush=True)
    if A >= p:
        raise SystemExit('search exhausted')


if __name__ == '__main__':
    with timed('total'):
        main()
