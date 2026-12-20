use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(load_json digest log_lines);
use Time::HiRes qw(usleep);

my $root=shift or die "expected a twelfth cache\n";
open my $h,'<','results/twelfth-pairs.csv' or die $!;
my (%rows,%seen);
<$h>;
while (<$h>) {
    chomp;
    my ($k,$repo,$fields,undef,undef,$n)=split /,/;
    die $k if exists $rows{$k};
    $rows{$k}=[$repo,$fields,$n];
}
open my $e,'<','whole/results/twelfth/eligibility.csv' or die $!;
<$e>;
while (<$e>) {
    my ($k,$repo,$primary)=(split /,/)[0,1,12];
    die $k unless $rows{$k}[0] eq $repo && @{$rows{$k}}==3;
    push @{$rows{$k}},$primary;
}
for my $file (sort glob "$root/jira/*/*.json") {
    my $page=load_json($file);
    for my $record (@{$page->{issues}}) {
        my ($k,$f)=@$record{qw(key fields)};
        next unless my $meta=$rows{$k};
        die $k if $seen{$k} || digest($f) ne $meta->[1] || @$meta!=4;
        my $desc=$f->{description};
        my @logs=log_lines($desc);
        die $k unless @logs==$meta->[2];
        my @prompts=grep {/\?\s+.+:\s*:\s*$/} split /\R|\x1c|\x1d|\x1e/,$desc;
        my @extra=grep {!scalar log_lines($_)} @prompts;
        my ($key,$version,$tag);
        for my $line (@extra) {
            if ($line=~/What is the release version for .*\?\s+\(([^()]+)\)\s+(\S+?):\s*:\s*$/i) {
                ($key,$version,$tag)=($1,$2,undef);
            } elsif (defined $key && $line=~/What is SCM release tag or label for .*\?\s+\(([^()]+)\)\s+(\S+?):\s*:\s*$/i && $key eq $1) {
                $tag=$2;
            }
        }
        my $paired=defined($version) && defined($tag) ? 1:0;
        my $snapshot=$paired && $tag=~/-\Q$version\E-SNAPSHOT$/ && $version!~/-SNAPSHOT$/ ? 1:0;
        $seen{$k}=join(',', $k,$meta->[0],$meta->[3],scalar(@logs),scalar(@prompts),
            scalar(@extra),$paired,$snapshot);
    }
    usleep(30000);
}
die "missing report" unless keys(%seen)==keys(%rows);
print "issue,repo,primary,logs,prompts,extra,release_tag_pair,snapshot_suffix\n";
print "$seen{$_}\n" for sort keys %seen;
