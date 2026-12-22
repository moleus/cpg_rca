use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum0);

my @base=qw(registered distant);
my @variants=qw(archive rotated activity);
my @ranks=(@base,'archiveOnly',map {my $b=$_;map {$b.'_'.$_} @variants} @base);

sub hit {return 0+($_[0]>0 && $_[0]<=10)}
sub flag {return $_[0]?1:0}

sub check {
    my ($old,$paired,$receipt,$e)=@_;
    my $k=$old->{issue};
    for my $r ($paired,$receipt) {
        die "$k key" if !$r || grep {$old->{$_} ne $r->{$_}} qw(issue repo wave);
    }
    die "$k group" unless $old->{separate}==$paired->{separate} &&
        $old->{difficult}==flag($paired->{group}=~/^(?:difficult|distant|unreached)$/);
    die "$k count" unless $old->{labels}==@$e && $old->{labels}==$paired->{labels} &&
        $old->{candidates}==$receipt->{pool} && $old->{candidates}==$paired->{candidates};
    die "$k history" unless $receipt->{records}==sum0(@$receipt{qw(clockSkip keySkip topicSkip empty used)}) &&
        $receipt->{supported}<=$receipt->{used} && $receipt->{matchedFiles}<=$receipt->{eligibleFiles};
    die "$k support" unless $paired->{marked}==$receipt->{marked} &&
        $paired->{labeled}==scalar(grep {$_->{strength}>0} @$e);
    die "$k receipt" if grep {$receipt->{$_}!~/^[a-f0-9]{64}$/} (@ranks,qw(signal selection history order manifest));
    my %result=(candidates=>$old->{candidates},labels=>scalar @$e,used=>$receipt->{used},
        active=>flag($receipt->{marked}),contact=>flag($paired->{labeled}),marked=>$receipt->{marked});
    for my $arm (@ranks) {
        my $rank=@$e ? min(map {$_->{$arm}} @$e) : 0;
        die "$k $arm" if $paired->{$arm}!=$rank || grep {$_->{$arm}<1 || $_->{$arm}>$old->{candidates}} @$e;
        $result{$arm}=hit($rank);
    }
    for my $b (@base) {
        die "$k baseline" unless $result{$b}==$old->{$b};
        my @possible;
        for my $t (@$e) {
            my $r=$t->{$b.'_within'};
            die "$k within" if $r<0 || $r>$t->{$b} || $r>$t->{$b.'_archive'} || ($t->{strength}>0 && !$r);
            push @possible,$t if hit($r);
        }
        my $supported=$b.'_markedFile';
        my $any=$b.'_anyFile';
        $result{$supported}=flag($result{$b} || grep {$_->{strength}>0} @possible);
        $result{$any}=flag($result{$b} || @possible);
        die "$k ceiling" if $result{$b.'_archive'}>$result{$supported} ||
            $paired->{$supported}!=$result{$supported} || $paired->{$any}!=$result{$any};
        for my $v (@variants) {
            my $a=$b.'_'.$v;
            $result{$a.'_gain'}=flag($result{$a} && !$result{$b});
            $result{$a.'_loss'}=flag(!$result{$a} && $result{$b});
        }
    }
    return \%result;
}

sub audit {
    my $path=shift;
    my $refs=index_by('results/writer-opportunities.csv','issue');
    my %checked;
    for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth)) {
        my $pairs=index_by("$path/$w-paired.csv",'issue');
        my $receipts=index_by("$path/$w-receipts.csv",'issue');
        my %methods;
        my %seen;
        for my $t (rows("$path/$w-edits.csv")) {
            my $k=$t->{issue};
            die "$k ID" unless exists $pairs->{$k} && !$seen{$k}{$t->{id}}++ &&
                $t->{id}>0 && $t->{id}<=$pairs->{$k}{candidates};
            push @{$methods{$k}},$t;
        }
        for my $k (sort keys %$pairs) {
            die "$k wave" unless $refs->{$k}{wave} eq $w && !$checked{$k};
            $checked{$k}=check($refs->{$k},$pairs->{$k},delete $receipts->{$k},$methods{$k}//[]);
        }
        die "$w receipt" if keys %$receipts;
    }
    die 'coverage' unless keys(%checked)==267 && keys(%checked)==keys(%$refs);
    my @cols=(qw(candidates labels used active contact marked),@ranks,
        sort grep {/_(gain|loss|anyFile|markedFile)$/} keys %{$checked{(sort keys %checked)[0]}});
    print join(',',qw(cohort group n repos need),@cols),"\n";
    for my $tag(qw(history twentieth)) {
        my @source=grep {($_->{wave} eq 'twentieth') == ($tag eq 'twentieth')} values %$refs;
        for my $group(qw(all difficult separate_difficult)) {
            my @panel=grep {($group eq 'all' || $_->{difficult}) &&
                ($group ne 'separate_difficult' || $_->{separate})} @source;
            my %repos=map {$_->{repo}=>1} @panel;
            my @rows=map {$checked{$_->{issue}}} @panel;
            next unless @rows;
            print join(',',$tag,$group,scalar @rows,scalar keys %repos,int((4*@rows+4)/5),
                       map {my $field=$_;sum0(map {$_->{$field}} @rows)} @cols),"\n";
        }
    }
}
audit(shift//'whole/results/changes44') unless caller;
1;
