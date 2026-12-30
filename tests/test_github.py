from unittest import TestCase
from unittest.mock import Mock, patch

from github.AuthenticatedUser import AuthenticatedUser
from github.GithubException import GithubException
from pyforgejo import Repository, User

from forgesync.github import GithubSyncer
from forgesync.mirror import PushMirrorConfig, Remirror
from forgesync.source import SourceRepository
from forgesync.sync import RepositorySkippedError


def source(empty: bool | None) -> SourceRepository:
    return SourceRepository(
        Repository(
            owner=User(login="source"),
            name="example",
            default_branch="main",
            empty=empty,
        )
    )


class GithubSyncerTests(TestCase):
    def setUp(self) -> None:
        self.user = Mock(spec=AuthenticatedUser, login="destination")
        self.user.get_repos.return_value = []
        self.mirrorer = Mock()
        with patch("forgesync.github.Github") as github:
            github.return_value.get_user.return_value = self.user
            self.syncer = GithubSyncer(
                instance="https://example.invalid",
                token="test",
                features=[],
                logger=Mock(),
                push_mirrorer=self.mirrorer,
                push_mirror_config=PushMirrorConfig("8h", Remirror.NO, True, False),
            )

    def test_empty_source_is_skipped_before_creating_a_mirror(self) -> None:
        repo = self.user.create_repo.return_value
        repo.get_contents.side_effect = GithubException(404, "Empty repository")
        repo.edit.side_effect = GithubException(422, "Cannot update default branch")

        with self.assertRaises(RepositorySkippedError):
            self.syncer.sync(source(True), "", [])

        self.user.create_repo.assert_not_called()
        self.mirrorer.mirror_repo.assert_not_called()

    def test_nonempty_or_unknown_source_still_updates_the_default_branch(self) -> None:
        for empty in (False, None):
            with self.subTest(empty=empty):
                repo = Mock(archived=False, fork=False)
                self.syncer.repos["example"] = repo
                self.syncer.sync(source(empty), "", [])
                self.assertEqual(repo.edit.call_args.kwargs["default_branch"], "main")
