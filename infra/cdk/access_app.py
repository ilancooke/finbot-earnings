"""Offline entry point for the replacement, separately administered access stack.

The original finbot-earnings-release-access stack and roles are historical. Retire
its bootstrap-role assumption during the authorized migration, after draining old
jobs. This module never deploys it or silently changes its existing identities.
"""
from infra.cdk.delivery_access import DeliveryAccessStack
from scripts.prepare_delivery_setup import main

if __name__ == "__main__":
    main()
