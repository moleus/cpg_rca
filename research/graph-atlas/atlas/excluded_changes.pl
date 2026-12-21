use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use ApacheFields qw(load_json log_lines production stamp);
use Time::HiRes qw(usleep);

my ($cache)=@ARGV;
die "expected intake 18 cache" unless @ARGV==1;
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $pins=load_json('eighteenth.json');
my $known=index_by('results/eighteenth-pairs.csv','issue');
my $intake=index_by('results/eighteenth-link.csv','prefix');
my @steps=qw(with_logs no_match several early accepted no_java excluded_paths additions_deletions added_files deleted_files identical_moves);
print join(',',qw(prefix repo),@steps),"\n";
for my $k (sort keys %$pins) {
    my ($repo,$head)=@{$pins->{$k}};
    my @git=('git','-C',"$cache/$repo.git");
    open my $log,'-|',@git,'log','--no-merges','--format=%H %P %ct %s',$head or die $!;
    my (%commits,%seen,%count);
    while (<$log>) {
        my ($fix,$parent,$t,$s)=split / /,$_,4;
        next unless defined $s && $parent=~/^[0-9a-f]{40}$/ && $s!~/\brevert(?:ed|s|ing)?\b/i;
        my %refs;
        while ($s=~/(?<![A-Z0-9])\Q$k\E-(\d+)\b/ig) { $refs{"$k-$1"}=1 }
        push @{$commits{(keys %refs)[0]}},[$fix,$parent,$t] if keys(%refs)==1;
    }
    close $log or die "$k history";
    for my $file (sort glob "$cache/jira/$k/*.json") {
        for my $issue (@{load_json($file)->{issues}}) {
            my $q=$issue->{key};
            die "$q duplicate" if $seen{$q}++;
            next unless log_lines($issue->{fields}{description});
            ++$count{with_logs};
            my $list=$commits{$q} // [];
            if (!@$list) { ++$count{no_match}; next }
            if (@$list>1) { ++$count{several}; next }
            my ($fix,$parent,$time)=@{$list->[0]};
            if ($time<stamp($issue->{fields}{created})) { ++$count{early}; next }
            if (my $r=delete $known->{$q}) {
                die "$q linkage" unless $r->{repo} eq $repo && $r->{fix} eq $fix && $r->{parent} eq $parent;
                ++$count{accepted};
                next;
            }
            open my $diff,'-|',@git,'diff-tree','--no-commit-id','--no-renames','-r','-z','--name-status',
                $parent,$fix,'--','*.java' or die $!;
            my ($java,$prod)=(0,0);
            {
                local $/="\0";
                while (my $status=<$diff>) {
                    my $path=<$diff>;
                    chomp($status,$path);
                    die "$q change" unless $status=~/^[AMDT]$/ && $path=~/\.java$/;
                    ++$java;
                    next unless production($path,'eighteenth');
                    die "$q production $status" unless $status=~/^[AD]$/;
                    ++$prod;
                    ++$count{$status eq 'A' ? 'added_files':'deleted_files'};
                }
            }
            close $diff or die "$q tree";
            if ($prod) {
                die "$q changes" unless $q eq 'HTRACE-259' && $fix eq '3c20489f82135341e86f1725b748320f373a4afe';
                open my $moves,'-|',@git,'diff-tree','--no-commit-id','-M100%','-r','-z','--name-status',
                    $parent,$fix,'--','*.java' or die $!;
                local $/="\0";
                my $same=0;
                while (my $status=<$moves>) {
                    my $from=<$moves>;
                    my $to=<$moves>;
                    chomp($status,$from,$to);
                    die "$q move" unless $status eq 'R100' && !!production($from,'eighteenth')==!!production($to,'eighteenth');
                    ++$same if production($from,'eighteenth');
                }
                close $moves or die "$q moves";
                die "$q moves" unless $same*2==$prod;
                $count{identical_moves}+=$same;
            }
            ++$count{!$java?'no_java':!$prod?'excluded_paths':'additions_deletions'};
        }
        usleep(100000);
    }
    my $r=$intake->{$k};
    my @n=map {$count{$_}//0} @steps;
    die "$k totals" unless keys(%seen)==$r->{issues} && $n[0]==$r->{with_logs}
        && $n[1]+$n[2]+$r->{unique_link_with_logs}==$n[0]
        && $n[3]+$r->{chronological}==$r->{unique_link_with_logs}
        && $n[4]==$r->{production_change} && $n[4]+$n[5]+$n[6]+$n[7]==$r->{chronological};
    print join(',',$k,$repo,@n),"\n";
}
die "unmatched acceptance" if keys %$known;
