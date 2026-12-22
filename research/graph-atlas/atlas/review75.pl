use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(digest);
use ReportChannels qw(observations);
use JSON::PP;

my $root=shift;
die if @ARGV;
my $diag=index_by('whole/results/transfers67/diagnostic.csv','issue');
my $notes=index_by('atlas/review75.tsv','issue');
my $signals=index_by('results/constraints42.csv','issue');
my $path=index_by('results/directions67.csv','issue');
my $stages=index_by('results/target-families.csv','issue');
my (%groups,%cases);
for my $k (keys %$diag) {
    my $c=$path->{$k};
    my ($prefix)=split /-/,$k;
    die $k unless $c->{any10}==0 && $c->{data}==0 && $c->{callOnly} && $notes->{$k}{measurement}
        && $notes->{$k}{observation} && $notes->{$k}{mechanism}=~/^[a-z]+$/;
    $groups{$c->{wave}}{$prefix}{$k}=1;
}
die unless keys(%$diag)==41 && keys(%$notes)==41;

sub verify {
    my ($w,$prefix,$wanted,$pairs,$targets)=@_;
    my @pages=glob("$root/$w/jira/$prefix/*.json");
    die unless @pages;
    open my $h,'-|','jq','-c','--argjson','ids',encode_json($wanted),
        '.issues[] | select($ids[.key]) | [.key,.fields]',@pages or die $!;
    my %seen;
    while (<$h>) {
        my ($k,$fields)=@{decode_json($_)};
        my $pair=$pairs->{$k};
        die $k if $seen{$k}++ || digest($fields) ne $pair->{fields_sha256};
        my ($logs,$headers,$frames)=observations($fields->{description});
        my @main=grep {!/^\s*Suppressed:/} @$headers;
        my $s=$signals->{$k};
        die $k unless @$logs==$s->{logs} && @main==$s->{headers} && @$frames==$s->{frames};
        my $names=0;
        for my $t (@{$targets->{$k}}) {
            my ($m)=$t=~/:\d+-\d+ (.+)$/ or die $t;
            $names++ if grep {/\.\Q$m\E\(/} @$frames;
        }
        print STDERR "$k $names frame name matches\n" if $names;
        local $ENV{GIT_NO_LAZY_FETCH}=1;
        local $ENV{GIT_NO_REPLACE_OBJECTS}=1;
        open my $f,'-|','git','-C',"$root/$w/$pair->{repo}.git",'cat-file','commit',$pair->{fix} or die $!;
        local $/;
        my ($header)=split /\n\n/,<$f>,2;
        close $f or die;
        my @parents=$header=~/^parent ([a-f0-9]{40})$/mg;
        die $k unless @parents==1 && $parents[0] eq $pair->{parent};
    }
    close $h or die $!;
    die $prefix unless keys(%seen)==keys(%$wanted);
}

my $n=0;
for my $w (sort keys %groups) {
    my $pairs=index_by("results/$w-pairs.csv",'issue');
    my (%targets,%methods);
    for my $r (rows("whole/results/$w/targets.tsv.gz")) {
        push @{$targets{$r->{issue}}},$r->{method} if exists $diag->{$r->{issue}};
    }
    for my $r (rows("whole/results/turns67/$w-edits.csv")) {
        my $k=$r->{issue};
        next unless exists $diag->{$k};
        die $k if $r->{wave} ne $w || $r->{data}!=-1 || $r->{distant}<=10 || $methods{$k}{$r->{id}};
        $methods{$k}{$r->{id}}=$r;
    }
    for my $prefix (sort keys %{$groups{$w}}) {
        my $want=$groups{$w}{$prefix};
        verify($w,$prefix,$want,$pairs,\%targets) if defined $root;
        for my $k (sort keys %$want) {
            my ($p,$d,$s,$st,$dir)=($pairs->{$k},$diag->{$k},$signals->{$k},$stages->{$k},$path->{$k});
            my @labels=values %{$methods{$k}};
            my @call=sort {$a <=> $b} map {$_->{call}} grep {$_->{call}>0} @labels;
            my @clean=grep {$_->{clean}} @labels;
            my ($best)=sort {$a <=> $b} map {$_->{distant}} @labels;
            die $k unless !exists $cases{$k} && @labels==$d->{edits} && @labels==@{$targets{$k}}
                && @labels==$st->{gold} && @labels==$dir->{labels} && $p->{repo} eq $st->{repo}
                && $d->{before}==$best && @call && $call[0]>=3 && @call==$dir->{mixed} && @call==$st->{call}
                && $s->{wave} eq $w && $p->{logs}==$s->{logs} && $dir->{separate}==$d->{separate};
            $n+=@labels;
            $cases{$k}=join(',', $w,$k,$p->{repo},$d->{separate},$notes->{$k}{mechanism},
                @$s{qw(logs headers frames)},scalar @labels,@$st{qw(retrieved expr)},scalar @call,
                scalar @clean,$call[0],$best,"https://github.com/apache/$p->{repo}/commit/$p->{fix}");
        }
    }
}
die unless $n==248 && keys(%cases)==41;
print "wave,issue,repo,separate,mechanism,logs,headers,frames,edits,retrieved,expr,called,clean,minCall,best,patch\n";
print "$cases{$_}\n" for sort keys %cases;
