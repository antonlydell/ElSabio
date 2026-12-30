# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The authorization of ElSabio in the shape of an AuthZEN access evaluation."""

# Local
from .core import decide, subject_from_user
from .models import Action, Decision, Resource, Subject
from .policy import SUBJECT_RANK, PolicyDecisionPoint, RankPolicy, RuleKey, rule_key

# The Public API
__all__ = [
    # core
    'decide',
    'subject_from_user',
    # models
    'Action',
    'Decision',
    'Resource',
    'Subject',
    # policy
    'SUBJECT_RANK',
    'PolicyDecisionPoint',
    'RankPolicy',
    'RuleKey',
    'rule_key',
]
