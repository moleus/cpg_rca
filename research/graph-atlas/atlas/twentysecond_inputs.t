use strict;
use warnings FATAL => 'all';
use Test::More;
use File::Temp qw(tempdir);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha256_hex);

chdir "$FindBin::Bin/.." or die $!;
sub raw {
    open my $h,'<:raw',$_[0] or die "$_[0] $!";
    local $/;
    return <$h>;
}
is(raw('twentysecond.json'),raw('results/reserve22.json'),'all resolved pins');
my $reader=tempdir(CLEANUP=>1).'/reader';
is(system($^X,'atlas/stage_twentysecond.pl',$reader),0,'fresh reader');
for my $name(qw(project_keys.sh check_inputs.pl project_census.pl project_observations.pl link_metadata.pl linked_trees.pl renamed_projects.pl excluded_changes.pl intake_boundary.pl history_membership.pl file_graph.pl families22.pl)) {
    like(raw("$reader/$name"),qr/twentysecond/,$name);
}
like(raw("$reader/check_inputs.pl"),qr/twentieth => 39, twentyfirst => 178/);
like(raw("$reader/history_membership.pl"),qr/==5249/);
like(raw("$reader/families22.pl"),qr/nineteenth twentieth twentyfirst twentysecond/);
my %checks=(
    'typed.py'=>'2fb7ac72e0393b8e5bddcb3fb3a613ac885500643f4e7af67ca8a1b8e87bea00',
    'remote.py'=>'9c9afc81194517e3b0a6a70210614a8a59e915127569e974f64b9646789525f7',
    'edit_owners.py'=>'b30ee8a49c1133916841e871faee6157ab8f5263f5aac1d6ee8c20f1b4275e7a',
    'families22.pl'=>'420a28af880e1daaa3586d16fcc4a58cf6eecc073c5f7170fb5c9ad8ebce4a28');
for my $name (sort keys %checks) {
    is(sha256_hex(raw("$reader/$name")),$checks{$name},$name);
}
open my $blind,'-|',$^X,'atlas/blind22.pl' or die $!;
my $code=join('',<$blind>);
close $blind or die 'scorer';
is(sha256_hex($code),'9168e7e9f8518fdf494cdd3919d8353ae0c8ded836133a8fafd260cdca6bf609','blind scoring adapter');
unlike($code,qr/state_links|atlas\.sources21/);
like($code,qr/choice\.worst\(scores\["distant"\]\)/);
my @affected=rows('whole/results/contacts45/twentyfirst/newlines.csv');
is(scalar @affected,31);
is(scalar(grep {$_->{bare_cr} && $_->{normalized_matches}==$_->{prior_only} &&
    $_->{numeric}==$_->{raw_declarations} && !$_->{raw_matches} &&
    !$_->{prior_direct} && !$_->{numeric_direct}} @affected),31);
SKIP: {
    skip 'previous reports ledger required',3 unless $ENV{ARCHIVE_INPUTS};
    my $ledger="$ENV{ARCHIVE_INPUTS}/twentysecond-history.csv";
    is(sha256_hex(raw($ledger)),'28432d5eb043ea7a15ee9f186326e4a60c6c943fe50beebba7c164c442cdb05e');
    my $old=index_by($ledger,'issue');
    is(scalar keys %$old,5249);
    is(scalar(grep {$old->{$_->{issue}}{fields_sha256} eq $_->{fields_sha256}} rows('results/twentyfirst-pairs.csv')),178);
}
done_testing;
