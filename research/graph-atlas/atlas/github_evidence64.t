use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use GithubEvidence qw(check_issue);
my $link={issue=>'GHDEMO-15',repo=>'demo',fix=>'d'x40,committed=>1704067200};
my $r={number=>15,url=>'https://api.github.com/repos/apache/demo/issues/15',node_id=>'n1',
    state=>'closed',state_reason=>'completed',labels=>[{name=>'kind/bug'}],title=>'formatter',
    body=>"WARN: format failed\n at x.y.m(T.java:7)",created_at=>'2023-12-31T23:59:55Z',
    updated_at=>'2024-01-03T00:00:00Z',closed_at=>'2024-01-01T00:00:10Z'};
my $c={event=>'closed',created_at=>$r->{closed_at},commit_id=>$link->{fix}};
my $v={id=>'n1',title=>$r->{title},body=>$r->{body},lastEditedAt=>undef};
my $fix='2024-01-01T00:00:00Z';
my $early='2023-12-31T23:59:59Z';
my $rename={event=>'renamed',created_at=>$early};
is check_issue($link,$r,[$c],$v,1),'candidate';
is check_issue($link,{%$r,labels=>[],type=>{name=>'Bug'}},[$rename,$c],{%$v,lastEditedAt=>$early},1),'candidate';
for my $a (
    [url=>'https://api.github.com/repos/apache/other/issues/15','identity'],
    [pull_request=>{},'pull'],[state_reason=>'duplicate','not_completed'],
    [title=>'security','excluded'],[labels=>['debug'],'not_bug'],
    [created_at=>$fix,'chronology'],[closed_at=>$early,'chronology'],
    [created_at=>'2023-02-29T00:00:00Z','dates_unknown'],
    [body=>' at x.y.m(T.java:7)','no_log']
) {
    is check_issue($link,{%$r,$a->[0]=>$a->[1]},[$c],$v,1),$a->[2],$a->[0];
}
is check_issue($link,$r,[$c],$v,0),'events_missing';
is check_issue($link,$r,[$c,{event=>'reopened'}],$v,1),'reopened';
is check_issue($link,$r,[$c,{%$rename,created_at=>$fix}],$v,1),'renamed';
is check_issue($link,$r,[$c,$c],$v,1),'closure_missing';
is check_issue($link,$r,[{%$c,commit_id=>'f'x40}],$v,1),'closure_other';
is check_issue($link,$r,[{%$c,created_at=>$early}],$v,1),'closure_time';
is check_issue($link,$r,[$c],{},1),'revision_unknown';
is check_issue($link,$r,[$c],{%$v,body=>'changed'},1),'revision_mismatch';
is check_issue($link,$r,[$c],{%$v,id=>'n2'},1),'revision_mismatch';
is check_issue($link,$r,[$c],{%$v,lastEditedAt=>$fix},1),'edited';
is check_issue($link,$r,[$c],{%$v,lastEditedAt=>'bad'},1),'dates_unknown';
done_testing;
