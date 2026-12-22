use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use ApacheFields qw(load_json log_lines production stamp digest);
use Time::HiRes qw(usleep);

my ($cache,$output)=@ARGV;
die "expected intake 20 cache and frame output" unless @ARGV==2;
open my $frames,'>',$output or die $!;
print $frames "issue,repo,fields_sha256,frame_matches,parent,fix,files\n";
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $pins=load_json('twentieth.json');
my $known=index_by('results/twentieth-pairs.csv','issue');
my $links=index_by('results/twentieth-link.csv','prefix');
my @steps=qw(total log log_and_frame log_long log_cutoff log_selected log_selected_frame selected_cutoff no_java native other_jvm script other_only frame_only frame_unique frame_timely frame_java);
print join(',',qw(prefix repo),@steps),"\n";
for my $k (sort keys %$pins) {
    my ($repo,$head)=@{$pins->{$k}};
    my @git=('git','-C',"$cache/$repo.git");
    open my $h,'-|',@git,'log','--no-merges','--format=%H %P %ct %s',$head or die $!;
    my (%commits,%n,%seen);
    while (<$h>) {
        my ($fix,$parent,$t,$s)=split / /,$_,4;
        next unless defined $s && $parent=~/^[0-9a-f]{40}$/ && $s!~/\brevert(?:ed|s|ing)?\b/i;
        my %keys;
        while ($s=~/(?<![A-Z0-9])\Q$k\E-(\d+)\b/ig) { $keys{"$k-$1"}=1 }
        push @{$commits{(keys %keys)[0]}},[$fix,$parent,$t] if keys(%keys)==1;
    }
    close $h or die $repo;
    for my $file (sort glob "$cache/jira/$k/*.json") {
        for my $item (@{load_json($file)->{issues}}) {
            my ($q,$fields)=@$item{qw(key fields)};
            die $q if $seen{$q}++;
            ++$n{total};
            my $text=$fields->{description}//'';
            my $matches=()=$text=~/\bat [\w.\$]+\([^()\r\n]*\.java:\d+\)/gu;
            my $frame=0+!!$matches;
            my @lines=log_lines($text);
            next unless @lines || $frame;
            my $cut=0;
            if (@lines) {
                ++$n{log};
                $n{log_and_frame}+=$frame;
                if (grep {length($_)==2000} @lines) {
                    ++$n{log_long};
                    $cut=0+!!grep {length($_)>2000 && scalar log_lines($_)} split /\R|\x1c|\x1d|\x1e/,$text;
                    $n{log_cutoff}+=$cut;
                }
            } else {++$n{frame_only}}
            my $refs=$commits{$q}//[];
            next unless @$refs==1;
            ++$n{frame_unique} unless @lines;
            my ($fix,$parent,$t)=@{$refs->[0]};
            next if $t<stamp($fields->{created});
            if (my $r=delete $known->{$q}) {
                die "$q link" unless @lines && $r->{fix} eq $fix && $r->{parent} eq $parent &&
                    $r->{fields_sha256} eq digest($fields) && @lines==$r->{logs};
                ++$n{log_selected};
                $n{log_selected_frame}+=$frame;
                $n{selected_cutoff}+=$cut;
                next;
            }
            ++$n{frame_timely} unless @lines;
            my @opts=@lines ? () : ('--diff-filter=M');
            open my $diff,'-|',@git,'diff-tree','--no-commit-id','--no-renames','-r','-z','--name-only',@opts,$parent,$fix or die $!;
            my %types;
            {
                local $/="\0";
                while (my $p=<$diff>) {
                    chomp $p;
                    if (!@lines) { ++$types{java} if production($p,'twentieth'); next }
                    die "$q Java" if $p=~/\.java$/;
                    $types{native}=1 if $p=~/\.(?:c|cc|cpp|cxx|h|hh|hpp|hxx|m|mm|go|rs)$/i;
                    $types{other_jvm}=1 if $p=~/\.(?:scala|kt|kts|groovy|clj)$/i;
                    $types{script}=1 if $p=~/\.(?:sh|py|js|ts|pl|rb)$/i;
                }
            }
            close $diff or die $q;
            if (@lines) {
                ++$n{no_java};
                ++$n{other_only} unless keys %types;
                ++$n{$_} for keys %types;
            } elsif ($types{java}) {
                ++$n{frame_java};
                print $frames join(',',$q,$repo,digest($fields),$matches,$parent,$fix,$types{java}),"\n";
            }
        }
        usleep(65000);
    }
    my $r=delete $links->{$k};
    die "$k totals" unless ($n{log}//0)==$r->{with_logs} && ($n{total}//0)==$r->{issues} &&
        ($n{no_java}//0)+($n{log_selected}//0)==$r->{chronological} && ($n{log_selected}//0)==$r->{production_change};
    print join(',',$k,$repo,map {$n{$_}//0} @steps),"\n";
}
die "unmatched" if keys(%$links) || keys(%$known);
close $frames or die $!;
