package main

import (
	"crypto/elliptic"
	"crypto/sha1"
	"flag"
	"fmt"
	"math/big"
	"os/exec"
	"strings"
	"time"
)

type Rand48 struct {
	state uint64
}

func NewRand48(seed uint32) *Rand48 {
	return &Rand48{
		state: uint64(seed)<<16 | 0x330e,
	}
}

func (r *Rand48) NextSeed() [20]byte {
	var seed [20]byte

	for i := range seed {
		r.state = (0x5deece66d*r.state + 0xb) &
			((1 << 48) - 1)

		seed[i] = byte(r.state >> 40)
	}

	return seed
}

func pow2(n uint) *big.Int {
	return new(big.Int).Lsh(big.NewInt(1), n)
}

func generateP() *big.Int {
	p := pow2(256)
	p.Sub(p, pow2(224))
	p.Add(p, pow2(192))
	p.Add(p, pow2(96))
	p.Sub(p, big.NewInt(1))
	return p
}

func generateC(seed [20]byte) *big.Int {
	h0 := sha1.Sum(seed[:])

	s := new(big.Int).SetBytes(seed[:])
	s.Add(s, big.NewInt(1))
	s.Mod(s, pow2(160))

	var next [20]byte
	s.FillBytes(next[:])

	h1 := sha1.Sum(next[:])

	c := new(big.Int).SetBytes(h0[:])
	c.Mod(c, pow2(95))
	c.Lsh(c, 160)
	c.Add(c, new(big.Int).SetBytes(h1[:]))

	return c
}

// Generate a coefficient b.
// Return nil if the candidate is invalid.
func generateB(p, c *big.Int) *big.Int {
	inv := new(big.Int).ModInverse(c, p)
	if inv == nil {
		return nil
	}

	r := new(big.Int).Mul(big.NewInt(-27), inv)
	r.Mod(r, p)

	// p = 3 mod 4.
	e := new(big.Int).Add(p, big.NewInt(1))
	e.Rsh(e, 2)

	b := new(big.Int).Exp(r, e, p)

	// Reject if r is not a quadratic residue.
	b2 := new(big.Int).Mul(b, b)
	b2.Mod(b2, p)

	if b2.Cmp(r) != 0 {
		return nil
	}

	// Reject singular curves:
	// 4a^3 + 27b^2 != 0 mod p, where a = -3.
	d := new(big.Int).Mul(b2, big.NewInt(27))
	d.Sub(d, big.NewInt(108))
	d.Mod(d, p)

	if d.Sign() == 0 {
		return nil
	}

	return b
}

// Compute the curve order using PARI/GP.
// Zero means that SEA detected a composite order.
func curveOrder(p, b *big.Int) (*big.Int, error) {
	script := fmt.Sprintf(`
E = ellinit([-3, %s], %s);
print(ellsea(E, 1));
quit;
`, b.String(), p.String())

	cmd := exec.Command(
		"gp", "-q", "-f",
		"-s", "64000000",
		"--default", "parisizemax=1000000000",
	)
	cmd.Stdin = strings.NewReader(script)

	out, err := cmd.CombinedOutput()
	if err != nil {
		return nil, fmt.Errorf("gp: %w: %s", err, out)
	}

	n, ok := new(big.Int).SetString(
		strings.TrimSpace(string(out)), 10,
	)
	if !ok {
		return nil, fmt.Errorf("invalid GP output: %s", out)
	}

	return n, nil
}

func acceptable(p, n *big.Int) bool {
	// Require a 256-bit prime order (h = 1).
	if n.BitLen() != 256 || !n.ProbablyPrime(64) {
		return false
	}

	// Reject anomalous curves.
	if n.Cmp(p) == 0 {
		return false
	}

	// Reject small embedding degrees.
	// Require p^k != 1 mod n for 1 <= k <= 100.
	v := big.NewInt(1)
	for k := 1; k <= 100; k++ {
		v.Mul(v, p)
		v.Mod(v, n)

		if v.Cmp(big.NewInt(1)) == 0 {
			return false
		}
	}

	return true
}

func main() {
	count := flag.Int("count", 1, "number of accepted curves")
	flag.Parse()

	t := time.Date(
		1997, time.August, 16,
		1, 52, 34, 0, time.UTC,
	).Unix()

	rng := NewRand48(uint32(t))
	p := generateP()
	a := new(big.Int).Sub(p, big.NewInt(3))

	accepted := 0

	for i := uint64(1); accepted < *count; i++ {
		fmt.Printf("trying: %d\n", i)
		seed := rng.NextSeed()
		c := generateC(seed)
		b := generateB(p, c)

		if b == nil {
			continue
		}

		n, err := curveOrder(p, b)
		if err != nil {
			panic(err)
		}

		if !acceptable(p, n) {
			continue
		}

		accepted++

		fmt.Printf("accepted  = %d\n", accepted)
		fmt.Printf("candidate = %d\n", i)
		fmt.Printf("seed      = %X\n", seed)
		fmt.Printf("p         = %064X\n", p)
		fmt.Printf("a         = %064X\n", a)
		fmt.Printf("c         = %064X\n", c)
		fmt.Printf("b         = %064X\n", b)
		fmt.Printf("n         = %064X\n", n)
		fmt.Printf("h         = 1\n")

		// Comparison only; not a selection criterion.
		std := elliptic.P256().Params()
		match := p.Cmp(std.P) == 0 &&
			b.Cmp(std.B) == 0 &&
			n.Cmp(std.N) == 0

		fmt.Printf("P-256     = %t\n\n", match)
	}
}
