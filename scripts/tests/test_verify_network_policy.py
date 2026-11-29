import unittest

from scripts import verify_network_policy as policy


class NetworkPolicyVerificationTests(unittest.TestCase):
    def test_initial_allow_is_not_accepted_without_two_later_denials(self):
        results = iter([True, False, False])
        observed = policy.wait_for_stable_denial(lambda: next(results), attempts=3)
        self.assertEqual(observed, [True, False, False])

    def test_never_enforced_policy_fails(self):
        with self.assertRaisesRegex(RuntimeError, "ordinary pod retained external access"):
            policy.wait_for_stable_denial(lambda: True, attempts=3)

    def test_single_failed_request_does_not_prove_enforcement(self):
        results = iter([False, True, False])
        with self.assertRaisesRegex(RuntimeError, "ordinary pod retained external access"):
            policy.wait_for_stable_denial(lambda: next(results), attempts=3)


if __name__ == "__main__":
    unittest.main()
